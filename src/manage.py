"""One bounded operation per request. Do not emit credentials or raw errors."""
import sys,os,json,hashlib,tempfile,subprocess,urllib.request,urllib.error,re
from pathlib import Path
os.umask(0o077)
base=Path.home()/'.orca'
code=base/'deepseek'
cfg=base/'models/config.json'
clients=('codex','claude')
def require(ok,why):
    if not ok:raise ValueError(why)
sys.path.insert(0,str(code))
if (code/"providers.py").exists():import providers as P
pattern=r'[a-zA-Z0-9][a-zA-Z0-9_./:-]{0,63}'
def cleanup(old,result):
    try:P.vault(old,'delete')
    except Exception:result['warning']='配置已更新，旧密钥未能从钥匙串移除'
def write_store(store):
    with tempfile.NamedTemporaryFile(dir=cfg.parent,mode='w',delete=False) as f:
        json.dump(store,f,ensure_ascii=False,indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,P.db)
def validate(c,custom=False):
    rows=c['models']
    require(1<=len(rows)<=64,'请保留 1 到 64 个型号')
    ids=set()
    for r in rows:
        key=r['id']
        require(re.fullmatch(pattern if custom else r'deepseek-[a-zA-Z0-9_.-]{1,80}',key) and key not in ids,'模型 ID 无效或重复，初始网关仅允许 deepseek- 型号')
        ids.add(key)
        require(0<len(r['label'].strip())<=64 and r['label'].isprintable(),'显示名称无效')
        require(set(r['clients'])<=set(clients),'无效客户端')
    require(any(r['id']==c['default'] and set(r['clients'])==set(clients) for r in rows),'默认模型需同时启用 Codex 和 Claude')
def revision():
    return hashlib.sha256(cfg.read_bytes()+(P.db.read_bytes() if P.db.exists() else b"")).hexdigest()
def save(c,rev):
    validate(c)
    require(not cfg.is_symlink() and revision()==rev,'配置已变化，请刷新')
    old=json.loads(cfg.read_text())
    require(old['gateway']==c['gateway'],'网关已变化，请刷新')
    with tempfile.NamedTemporaryFile(dir=cfg.parent,mode='w',delete=False) as f:
        json.dump(c,f,ensure_ascii=False,indent=2);f.write('\n')
    try:
        cfg.with_name('config.before-panel.json').write_bytes(cfg.read_bytes())
        os.replace(f.name,cfg)
    finally:Path(f.name).unlink(missing_ok=True)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a):return None
def probe(c,custom,client):
    os.environ["ORCA_MODEL_CLIENT"]=client
    import registry
    url=P.endpoint(c['gateway'])
    if custom:key=P.vault(c)
    else:
        require(registry.url==c['gateway'] and not registry.profile,'请先启用初始网关再测试')
        key=registry.secret()
    req=urllib.request.Request(url+'/models',headers={'Authorization':'Bearer '+key})
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with op.open(req,timeout=6) as r:
        return sorted({m['id'] for m in json.loads(r.read(2000000))['data'] if re.fullmatch(pattern if custom else r'deepseek-[a-zA-Z0-9_.-]{1,80}',m.get('id',''))})[:100]
def run(q):
    action=q['action']
    if not cfg.exists():
        if action=='install':
            subprocess.run(['/usr/bin/open','-a','Terminal',str(Path(__file__).resolve().parents[1]/'adapter/Install.command')],check=True)
        return {'ready':False}
    sys.path.insert(0,str(code))
    require((code/'providers.py').exists() and (code/'provider-vault').exists(),'本机适配器需要升级到 v2')
    from runtime import call
    import fcntl
    lock=open(cfg.parent/'panel.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX)
    initial=json.loads(cfg.read_text());validate(initial)
    store=P.load()
    client=q.get('client','codex')
    require(client in clients,'客户端无效')
    selected=P.selections(store)
    active=selected[client]
    items=store['items']
    c=items.get(active,initial)
    if action not in ('read','toggle'):require(revision()==q.get('rev'),'配置已变化，请刷新')
    paths={'codex':code/'codex-router','claude':code/'claude-both'}
    link=base/'models/codex'
    if link.is_symlink() and link.resolve()==paths['codex']:paths['codex']=link
    def states():
        overrides=call('settings.get',{})['settings']['agentCmdOverrides']
        return {k:('on' if overrides.get(k)==str(v) else 'other' if overrides.get(k) else 'off') for k,v in paths.items()}
    state=states()
    result={}
    if action=='toggle':
        k=q['client']
        require(k in clients and state[k]!='other' and type(q['enabled']) is bool,'检测到其他启动器，请保留原配置')
        require(os.access(paths[k],os.X_OK),'找不到启动器')
        call('settings.mutateAgentLaunch',dict(type='command',agent=k,value=str(paths[k]) if q['enabled'] else ''))
        state=states();require((state[k]=='on')==q['enabled'],'入口状态未更新')
    elif action in ('upsert','activate','delete','save','probe'):
        import uuid
        pid=q.get('pid',active)
        old=items.get(pid)
        if action=='upsert':
            require(pid=='' or old,'不能覆盖初始网关')
            name=q['name'].strip()
            require(0<len(name)<=32 and name.isprintable(),'请填写供应商名称，最多 32 字')
            require(all(x['name']!=name for i,x in items.items() if i!=pid) and name!='DeepSeek','供应商名称重复')
            url=P.endpoint(q['url'])
            key=q['key'].strip()
            require(key or (old and old['gateway']==url),'新增或修改 URL 时必须输入新 Key')
            require(not key or re.fullmatch('[!-~]{1,4000}',key),'Key 格式无效')
            pid=pid or uuid.uuid4().hex
            mid=q['model'].strip()
            rows=old['models'] if old else [dict(id=mid,label=mid,clients=list(clients))]
            profile=dict(name=name,gateway=url,models=rows,default=old['default'] if old else mid,ref=uuid.uuid4().hex if key else old['ref'])
            validate(profile,True)
            require(old or len(items)<32,'最多 32 个供应商')
            items[pid]=profile
            if key:P.vault(profile,'import',key)
            try:write_store(store)
            except Exception:
                if key:P.vault(profile,'delete')
                raise
            if key and old:cleanup(old,result)
        elif action=='activate':
            require(pid=='builtin' or old,'供应商不存在')
            selected[client]=pid
            store['selected']=selected
            store.pop('active',None)
            write_store(store)
        elif action=='delete':
            require(old and pid not in selected.values(),'请先切换到其他供应商')
            del items[pid]
            write_store(store)
            cleanup(old,result)
        elif action=='save':
            c['models']=[dict(id=r['id'],label=r['label'],clients=r['clients']) for r in q['rows']]
            c['default']=q['default']
            if active=='builtin':save(c,q['rev'])
            else:
                validate(c,True)
                write_store(store)
        else:
            require(pid=='builtin' or old,'供应商不存在')
            result['available']=probe(old or initial, bool(old),client)
        active=selected[client]
        c=items.get(active,initial)
    elif action!='read':raise ValueError('不支持的操作')
    profiles=[dict(pid=i,name=x.get('name','DeepSeek'),url=x['gateway'],count=len(x['models']),model=x['default']) for i,x in [('builtin',initial),*items.items()]]
    return dict(ready=True,client=client,selected=selected,active=active,profiles=profiles,gateway=c['gateway'],rows=c['models'],default=c['default'],rev=revision(),states=state,**result)
if __name__=='__main__':
    try:print(json.dumps(run(json.load(sys.stdin))))
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired):print(json.dumps(dict(error='本机操作失败，若钥匙串授权被取消或超时，请允许后重试')))
    except urllib.error.HTTPError as e:print(json.dumps(dict(error='网关返回 HTTP '+str(e.code))))
    except (urllib.error.URLError,TimeoutError):print(json.dumps(dict(error='网关连接失败，请检查网络')))
    except ValueError as e:print(json.dumps(dict(error=str(e)[:90])))
    except (Exception,SystemExit):print(json.dumps(dict(error='读取失败，请检查 Orca 运行状态、适配器和钥匙串。')))
