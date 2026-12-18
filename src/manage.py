import sys,os,json,hashlib,tempfile,urllib.request,urllib.error,re,uuid,fcntl
from pathlib import Path
os.umask(0o077)
code=Path(__file__).resolve().parents[1]/'adapter/assets/mac'
sys.path.insert(0,str(code))
import providers as P
from runtime import call
clients=('codex','claude')
paths={k:P.root/(k+'-entry') for k in clients}
pattern=r'[a-zA-Z0-9][a-zA-Z0-9_./:-]{0,63}'
def require(ok,why):
    if not ok:raise ValueError(why)
def atomic(path,text,mode=0o600):
    with tempfile.NamedTemporaryFile(dir=path.parent,mode='w',delete=False) as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(f.name,mode)
    os.replace(f.name,path)
def rev():
    return hashlib.sha256(P.db.read_bytes()).hexdigest() if P.db.exists() else ''
def validate(c):
    rows=c['models']
    require(1<=len(rows)<=64,'请保留 1 到 64 个型号')
    ids=set()
    for r in rows:
        key=r['id']
        require(re.fullmatch(pattern,key) and key not in ids,'模型 ID 无效或重复')
        ids.add(key)
        require(0<len(r['label'].strip())<=64 and r['label'].isprintable(),'显示名称无效')
        require(set(r['clients'])<=set(clients),'无效客户端')
    require(any(r['id']==c['default'] and set(r['clients'])==set(clients) for r in rows),'默认模型需同时启用两个客户端')
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a):return None
def probe(url,key):
    req=urllib.request.Request(url+'/models',headers={'Authorization':'Bearer '+key})
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with op.open(req,timeout=9) as r:
        data=json.loads(r.read(2000000)).get('data',[])
        ids=sorted({m['id'] for m in data if re.fullmatch(pattern,m.get('id',''))})
        ids.sort(key=lambda x:(bool(re.search('embed|audio|image|tts|rerank|whisper',x,re.I)),
                               x.lower()!='deepseek-v4.1-flash',not x.startswith('deepseek-')))
        return ids[:100]
def has_reply(data):
    if not isinstance(data,dict) or data.get('error') or data.get('status','completed')!='completed':return False
    for item in data.get('output') or []:
        if item.get('type')!='message' or item.get('role')!='assistant':continue
        for block in item.get('content') or []:
            text=block.get('text')
            if block.get('type')=='output_text' and isinstance(text,str) and text.strip():return True
    return False
def chat_probe(p):
    body=dict(model=p['default'],input=[dict(role='user',content='你好')],stream=True,store=False,max_output_tokens=256)
    req=urllib.request.Request(P.endpoint(p['gateway'])+'/responses',data=json.dumps(body,ensure_ascii=False).encode(),headers={'Authorization':'Bearer '+P.vault(p),'Content-Type':'application/json','Accept':'text/event-stream'})
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with op.open(req,timeout=20) as r:
        if r.headers.get_content_type()=='application/json':
            return has_reply(json.loads(r.read(2000000)))
        reply=False
        for line in r:
            if not line.startswith(b'data:'):continue
            if line[5:].strip()==b'[DONE]':break
            e=json.loads(line[5:])
            if e.get('type') in ('response.failed','error','response.incomplete'):return False
            if e.get('type')=='response.output_text.delta' and isinstance(e.get('delta'),str) and e['delta'].strip():reply=True
            if e.get('type')=='response.completed':
                data=e.get('response') or {}
                return has_reply(data) or (reply and data.get('status')=='completed' and not data.get('error'))
    return False
def overrides():
    return call('settings.get',{})['settings'].get('agentCmdOverrides',{})
def entry(k):
    binary=P.binary(k)
    if not binary:return False
    target=code/('router.py' if k=='codex' else 'claude-both')
    # A disconnected entry can only start the native client.
    atomic(paths[k],f"""#!/usr/bin/python3 -I
import os,sys,runpy,socket
cli={binary!r}
try:
 with socket.socket(socket.AF_UNIX) as s:
  s.settimeout(1)
  s.connect({str(P.root/'worker.sock')!r})
  s.sendall(b'{{"op":"ping"}}\\n')
  live=s.recv(8)==b'ok'
except OSError:live=False
if not live or not os.path.isfile({str(target)!r}) or ({k!r}=='codex' and 'app-server' not in sys.argv):
 os.execv(cli,[cli]+sys.argv[1:])
sys.dont_write_bytecode=True
sys.path.insert(0,{str(code)!r})
runpy.run_path({str(target)!r},run_name='__main__')
""",0o700)
    return True
def available(profile):
    try:return bool(P.vault(profile))
    except (OSError,ValueError):return False
def sync(store,stop=False):
    old=overrides()
    changed=[]
    try:
        for k,path in paths.items():
            if old.get(k) not in (None,'',str(path)):continue
            on=not stop and store['enabled'].get(k) and any(available(x) for x in store['items'].values()) and entry(k)
            value=str(path) if on else ''
            if (old.get(k) or '')==value:continue
            changed.append(k)
            call('settings.mutateAgentLaunch',dict(type='command',agent=k,value=value))
            require((overrides().get(k) or '')==value,'入口未生效')
    except BaseException:
        for k in reversed(changed):
            call('settings.mutateAgentLaunch',dict(type='command',agent=k,value=old.get(k) or ''))
        raise
def run(q):
    P.root.mkdir(mode=0o700,parents=True,exist_ok=True)
    lock=open(P.root/'panel.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX)
    store=P.load()
    items=store['items']
    sel=store['selected']
    action=q['action']
    client=q.get('client','codex')
    require(client in clients,'客户端无效')
    if action in ('start','stop'):
        if items or action=='stop':sync(store,action=='stop')
        return {}
    if not items and action=='read':return dict(ready=False)
    if action!='read':require(rev()==q.get('rev',''),'配置已变化，请刷新')
    pid=q.get('pid',sel.get(client,''))
    old=items.get(pid)
    result={}
    if action=='upsert':
        require(not pid or old,'供应商不存在')
        url=P.endpoint(q['url'])
        name=q.get('name','').strip() or urllib.parse.urlsplit(url).hostname
        require(0<len(name)<=64 and name.isprintable(),'名称最多 64 字')
        require(all(x['name']!=name for i,x in items.items() if i!=pid),'名称重复，请填写其他名称')
        key=q.get('key','').strip()
        require(key or (old and old['gateway']==url),'新增或修改 URL 时必须输入 Key')
        require(not key or re.fullmatch('[!-~]{1,4000}',key),'Key 格式无效')
        mid=q.get('model','').strip()
        if not old and not mid:
            ids=probe(url,key)
            require(ids,'未获取到模型，请手填模型 ID')
            mid=ids[0]
            result['available']=ids
        rows=old['models'] if old else [dict(id=mid,label=mid,clients=list(clients))]
        p=dict(name=name,gateway=url,apiKey=key or old.get('apiKey',''),models=rows,default=old['default'] if old else mid,ref=uuid.uuid4().hex if key else old['ref'])
        validate(p)
        require(old or len(items)<32,'最多 32 个供应商')
        pid=pid or uuid.uuid4().hex
        if not items:
            require(any(P.binary(k) for k in clients),'请先安装 Codex 或 Claude Code')
            for k in clients:
                sel[k]=pid
                store['enabled'][k]=bool(P.binary(k))
            for sub in ('state','home'):(P.root/sub).mkdir(exist_ok=True)
            atomic(P.root/'home/config.toml','model_provider="deepseek"\nsandbox_mode="workspace-write"\napproval_policy="on-request"\n[model_providers.deepseek]\nname="API"\nwire_api="responses"\nenv_key="DEEPSEEK_API_KEY"\nrequires_openai_auth=false\n')
        items[pid]=p
    elif action=='toggle':
        require(type(q['enabled']) is bool and P.binary(client),'找不到客户端')
        store['enabled'][client]=q['enabled']
    elif action=='activate':
        require(old,'供应商不存在')
        sel[client]=pid
    elif action=='delete':
        require(old and pid not in sel.values(),'请先切换到其他供应商')
        items.pop(pid)
    elif action=='save':
        p=items[sel[client]]
        p['models']=[dict(id=r['id'],label=r['label'],clients=r['clients']) for r in q['rows']]
        p['default']=q['default']
        validate(p)
    elif action=='probe':
        require(old,'供应商不存在')
        require(chat_probe(old),'测试失败，模型没有返回有效文本或回复未完成')
        result['tested']=old['default']
    elif action=='catalog':
        require(old,'供应商不存在')
        result['available']=probe(old['gateway'],P.vault(old))
    elif action!='read':raise ValueError('无效操作')
    if action not in ('probe','catalog','read'):
        before=P.db.read_text() if P.db.exists() else None
        try:
            atomic(P.db,json.dumps(store,ensure_ascii=False,indent=2))
            sync(store)
        except BaseException:
            if before is None:P.db.unlink(missing_ok=True)
            else:atomic(P.db,before)
            raise
    active=sel[client]
    c=items[active]
    ov=overrides()
    states={k:('on' if ov.get(k)==str(v) else 'other' if ov.get(k) else 'off') for k,v in paths.items()}
    profiles=[dict(pid=i,name=x['name'],url=x['gateway'],count=len(x['models']),model=x['default']) for i,x in items.items()]
    return dict(ready=True,missing=not available(c),client=client,selected=sel,active=active,profiles=profiles,gateway=c['gateway'],rows=c['models'],default=c['default'],rev=rev(),states=states,**result)
if __name__=='__main__':
    try:print(json.dumps(run(json.load(sys.stdin))))
    except urllib.error.HTTPError as e:print(json.dumps(dict(error='网关返回 HTTP '+str(e.code)+'，请检查 URL、Key 或手填模型 ID')))
    except (urllib.error.URLError,TimeoutError):print(json.dumps(dict(error='连接失败，请检查网络或手填模型 ID')))
    except json.JSONDecodeError:print(json.dumps(dict(error='无法解析返回内容，请检查地址或手填模型 ID')))
    except ValueError as e:print(json.dumps(dict(error=str(e)[:100])))
    except (Exception,SystemExit):print(json.dumps(dict(error='操作失败，请检查 Orca 和插件状态')))
