import json,re,shutil,os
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
 data=json.loads(db.read_text()) if db.exists() else {}
 if 'byClient' not in data:
  groups={}
  for k in ('codex','claude'):
   groups[k]={}
   for pid,p in data.get('items',{}).items():
    rows=[dict(r,clients=[k]) for r in p['models'] if k in r['clients']]
    if rows:groups[k][pid]=dict(p,models=rows,default=rows[0]['id'])
  data=dict(byClient=groups,enabled=data.get('enabled',{}))
 return data
def endpoint(value):
 v=value.strip().rstrip('/')
 if not re.fullmatch(r'https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~-]+)*',v) or len(v)>300 or not urlsplit(v).hostname or urlsplit(v).port==0 or any(x in ('.','..') for x in v.split('/')):
  raise ValueError('请输入 API 基础 URL，不能包含账号、查询参数或密钥')
 if v.endswith(('/responses','/messages','/chat/completions','/models')):raise ValueError('请填写基础 URL，去掉具体接口名')
 return v if urlsplit(v).path else v+'/v1'
def vault(p):
 key=p.get('apiKey','')
 if not key:raise ValueError('请填写 API Key')
 return key
