import hashlib,json,re,socket,shutil,os
from pathlib import Path
from urllib.parse import urlsplit
root=Path.home()/'.orca/model-manager'
db=root/'providers.json'
def binary(client):
 choices={'claude':[Path.home()/'.local/bin/claude'],'codex':[Path('/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex'),Path('/Applications/Codex.app/Contents/Resources/codex')]}
 for p in choices[client]+[Path(d)/client for d in ('/opt/homebrew/bin','/usr/local/bin')]+[shutil.which(client)]:
  if p and os.path.isfile(p) and os.access(p,os.X_OK):return str(p)
 return None
def load():
 return json.loads(db.read_text()) if db.exists() else dict(selected={},items={},enabled={})
def request(**q):
 with socket.socket(socket.AF_UNIX) as s:
  s.settimeout(5)
  s.connect(str(root/'worker.sock'))
  s.sendall(json.dumps(q).encode()+b'\n')
  return s.makefile().read(5000)
def endpoint(value):
 v=value.strip().rstrip('/')
 if not re.fullmatch(r'https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~-]+)*',v) or len(v)>300 or not urlsplit(v).hostname or urlsplit(v).port==0 or any(x in ('.','..') for x in v.split('/')):
  raise ValueError('请输入 API 基础 URL，不能包含账号、查询参数或密钥')
 if v.endswith(('/responses','/messages','/chat/completions','/models')):raise ValueError('请填写基础 URL，去掉具体接口名')
 return v if urlsplit(v).path else v+'/v1'
def vault(p,op='read',key='',auth=''):
 account=hashlib.sha256((p['ref']+' '+endpoint(p['gateway'])).encode()).hexdigest()
 result=request(op=op,id=account,key=key,auth=auth)
 if not result or (op!='read' and result!='ok'):raise ValueError('Orca 密钥不可用，请编辑供应商并重新填写 Key')
 return result
