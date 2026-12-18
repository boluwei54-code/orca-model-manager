#!/usr/bin/python3
"""Orca stdio adapter. Official and Orca use separate Codex processes."""
import sys,os,json,subprocess,threading,queue,uuid,signal,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
from providers import binary,root
CLI=binary('codex')
from registry import default as DS,models,actual,fingerprint,active,owner,efforts,selected_effort
MODELS=models('codex')
SID=os.getenv('ORCA_AGENT_SESSION_ID','')
os.umask(0o077)
catalog=dict(id=DS,model=DS,displayName='API',description='Orca · 切换会同步对话文本',hidden=False,isDefault=False,inputModalities=['text'],supportsPersonality=False)
lock=threading.RLock()
children=[]
sessions={}
pending={}
requests={}
clients={}
def send(msg):
 with lock:print(json.dumps(msg,ensure_ascii=False),flush=True)
def remap(obj,src,dst):
 if not src:return obj
 if isinstance(obj,dict):return {k:remap(v,src,dst) for k,v in obj.items()}
 if isinstance(obj,list):return [remap(v,src,dst) for v in obj]
 return dst if obj==src else obj
class Peer:
 def __init__(self,ds):
  self.ds=ds
  self.waiting={}
  args=[sys.executable,'-IB',str(ROOT/'cc.py'),'run'] if ds else [CLI]
  self.p=subprocess.Popen(args+sys.argv[1:],stdin=-1,stdout=-1,text=True,bufsize=1,env=dict(os.environ,ORCA_ROUTE_PROVIDER=ds,ORCA_EXPECT_PROVIDER=fingerprint(ds)) if ds else None)
  children.append(self)
  threading.Thread(target=self.pump,daemon=True).start()
 def put(self,m):
  print(json.dumps(m),file=self.p.stdin,flush=True)
 def ask(self,method,**params):
  i='router-'+str(uuid.uuid4());q=queue.Queue()
  self.waiting[i]=q
  self.put(dict(method=method,id=i,params=params))
  r=q.get(timeout=22)
  if 'error' in r:raise ValueError(method+' failed: '+str(r['error'].get('code')))
  return r['result']
 def pump(self):
  current=None
  for l in self.p.stdout:
   m=json.loads(l);i=m.get('id');method=m.get('method')
   if method is None and i in self.waiting:
    self.waiting.pop(i).put(m);continue
   if method and i is not None:
    if self.ds:
     new='ds-'+str(uuid.uuid4());clients[new]=(self,i);m['id']=new
   elif method is None and i in pending:
    req=pending.pop(i);action=req['method'];d=m.get('result') or {}
    if action=='model/list' and 'data' in d and not d.get('nextCursor') :
     for mid,label in MODELS.items():
      levels=[dict(reasoningEffort=x,description=x.title()) for x in efforts(mid)]
      if not any(x.get('id')==mid for x in d['data']):d['data'].append(dict(catalog,id=mid,model=mid,defaultReasoningEffort=selected_effort(mid,None) or 'medium',supportedReasoningEfforts=levels,displayName='Codex · '+label))
    if action in ('thread/start','thread/resume') and 'thread' in d:
     current=Session(d['thread']['id'],req.get('params') or {})
     sessions[current.tid]=current
     if current.selected:d['model']=current.chosen
   if self.ds:
    current=getattr(self,"session",None)
    if not current or current.other is not self or not current.otherid:continue
    if method in ('thread/started','account/updated','account/rateLimits/updated','model/rerouted'):continue
    m=remap(m,current.otherid,current.tid)
   send(m)
class Session:
 def __init__(self,tid,params):
  self.tid=str(uuid.UUID(tid))
  self.path=root/'state'/self.tid
  self.info=json.loads(self.path.read_text()) if self.path.exists() else {}
  self.chosen=params.get('model') if params.get('model') in MODELS else self.info.get('chosen',DS)
  self.selected=params.get('model') in MODELS or (not params.get('model') and self.info.get('ds',False))
  self.otherid=None
  self.other=None
  self.params={k:v for k,v in params.items() if k in ('cwd','sandbox','approvalPolicy','approvalsReviewer','personality','developerInstructions') and v is not None}
 def save(self):
  tmp=self.path.with_suffix('.'+str(os.getpid()))
  tmp.write_text(json.dumps(self.info));tmp.replace(self.path)
 def connect(self,mid):
  pid=owner(mid)
  if self.otherid and self.other.ds==pid:return
  if self.other:
   self.otherid=None
   self.other.p.terminate()
   self.other.p.wait(timeout=5)
  self.other=Peer(pid)
  self.other.session=self
  self.other.ask('initialize',**init)
  self.other.put(dict(method='initialized'))
  opts=dict(self.params,model=actual(mid))
  # Applies to both fresh and resumed external threads.
  opts['developerInstructions']=self.params.get('developerInstructions','')+(
   "\nThe conversation may include transferred history with missing tool results. "
   "Treat past completion claims as unverified. For current execution requests, "
   "use available tools to inspect the current workspace, perform authorized work "
   "and verify results before reporting success. Do not replay prior actions. "
   "If blocked, report the blocker. Answer ordinary questions directly.")
  if self.info.get('secondary'):
   d=self.other.ask('thread/resume',threadId=self.info['secondary'],**opts)
  else:d=self.other.ask('thread/start',**opts)
  if d['modelProvider']!='deepseek' or d['model']!=actual(mid):raise ValueError('unexpected provider')
  self.info['provider']=pid
  self.otherid=d['thread']['id']
  self.info['secondary']=self.otherid
 def switch(self,ds):
  if not ds and not self.info.get('ds'):return
  self.connect(self.chosen)
  if ds==bool(self.info.get('ds')):return
  src,dst,old,new,key=(official,self.other,self.tid,self.otherid,'gpt') if ds else (self.other,official,self.otherid,self.tid,'flash')
  turns=src.ask('thread/read',threadId=old,includeTurns=True)['thread']['turns']
  items=[]
  for turn in turns[self.info.get(key,0):]:
   actions=[]
   for x in turn['items']:
    if x['type'] in ('commandExecution','fileChange','mcpToolCall','dynamicToolCall'):
     status=x.get('status','unknown')
     if status not in ('completed','failed','declined','inProgress'):status='unknown'
     code=x.get('exitCode')
     actions.append(x['type']+' '+status+(' exit='+str(code) if type(code) is int else ''))
     continue
    if x['type']=='userMessage':
     text='\n'.join(i.get('text','') for i in x['content'] if i['type']=='text')
     role='user'
    elif x['type']=='agentMessage' and x.get('phase')!='commentary':
     text=x.get('text','');role='assistant'
    else:continue
    if text:items.append(dict(type='message',role=role,content=[dict(type='input_text' if role=='user' else 'output_text',text=text)]))
   if actions:
    # Never transfer raw tool output, command arguments or patches.
    note='[Historical tool activity, no output transferred] '+', '.join(actions[-12:])
    items.append(dict(type='message',role='assistant',content=[dict(type='output_text',text=note)]))
  if items:dst.ask('thread/inject_items',threadId=new,items=items)
  self.info.update({key:len(turns),'ds':ds});self.save()
def route(m):
 global init
 method=m.get('method');i=m.get('id');params=m.get('params') or {}
 if method=='initialize':init=params
 if not method and i in clients:
  peer,m['id']=clients.pop(i);peer.put(m);return
 current=sessions.get(params.get('threadId'))
 if method in ('thread/start','thread/resume','turn/start'):
  settings=((params.get('collaborationMode') or {}).get('settings') or {})
  nested=settings.get('model')
  if str(nested).startswith('ext-'):
   if not params.get('model'):
    params=dict(params,model=nested)
   elif params['model']!=nested:
    raise ValueError('Conflicting model selection')
   m=dict(m,params=params)
  if method=='turn/start' and not current and str(params.get('model')).startswith('ext-'):
   tid=str(uuid.UUID(params['threadId']))
   current=Session(tid,params)
   sessions[tid]=current
 if method in ('thread/start','thread/resume','turn/start') and str(params.get('model')).startswith(('deepseek-','ext-')) and params['model'] not in MODELS:raise ValueError('Model unavailable')
 if method and i is not None:pending[i]=m
 if method in ('thread/start','thread/resume') and params.get('model') in MODELS:
  m=dict(m,params={k:v for k,v in params.items() if k!='model'})
 if current and params.get('threadId')==current.tid:
  if method=='turn/start':
   ds=params['model'] in MODELS if params.get('model') else current.selected
   if ds:
    current.chosen=params.get('model') or current.chosen
    if current.chosen not in MODELS:raise ValueError('Model unavailable')
   current.switch(ds)
   current.selected=ds
   if ds:
    current.info['chosen']=current.chosen;current.save()
    params=dict(params,model=actual(current.chosen))
    mode=params.get('collaborationMode')
    settings=(mode or {}).get('settings') or {}
    effort=selected_effort(current.chosen,params.get('effort') or settings.get('reasoning_effort') or settings.get('reasoningEffort'))
    if effort:params['effort']=effort
    else:params.pop('effort',None)
    if mode and settings:
     settings=dict(settings,model=actual(current.chosen))
     if effort:
      settings['reasoning_effort']=effort
      if 'reasoningEffort' in settings:settings['reasoningEffort']=effort
     params['collaborationMode']=dict(mode,settings=settings)
    for k in ('serviceTier','serviceTierForTurn','summary'):params.pop(k,None)
    m=dict(m,params=params)
  if current.selected and current.otherid and method in ('turn/start','turn/steer','turn/interrupt'):
   current.other.put(remap(m,current.tid,current.otherid));return
 if method in ('thread/start','thread/resume','turn/start'):
  outgoing=m.get('params') or {}
  if any(str(v).startswith('ext-') for v in (outgoing.get('model'),((outgoing.get('collaborationMode') or {}).get('settings') or {}).get('model'),(outgoing.get('config') or {}).get('model'))):
   raise ValueError('External model blocked on official channel')
 official.put(m)
def close(*args):
 for peer in children:
  if peer.p.poll() is None:peer.p.terminate()
 if args:sys.exit(0)
if __name__=='__main__':
 current=None
 signal.signal(signal.SIGTERM,close)
 official=Peer(False)
 try:
  for line in sys.stdin:
   m=json.loads(line)
   try:route(m)
   except Exception as exc:
    pending.pop(m.get('id'),None)
    send(dict(id=m.get('id'),error=dict(code=-32603,message='Orca 本地分流失败，未自动切换供应商。'+type(exc).__name__+(' '+str(exc) if isinstance(exc,ValueError) else ''))))
 finally:close()
