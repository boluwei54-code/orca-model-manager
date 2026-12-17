import hashlib,json,re,subprocess
from pathlib import Path
from urllib.parse import urlsplit
root=Path(__file__).resolve().parent
db=root.parent/'models/providers.json'
def load():
 return json.loads(db.read_text()) if db.exists() else dict(active='builtin',items={})
def endpoint(value):
 v=value.strip().rstrip('/')
 if not re.fullmatch(r'https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~-]+)*',v) or len(v)>300 or not urlsplit(v).hostname or urlsplit(v).port==0 or any(x in ('.','..') for x in v.split('/')):
  raise ValueError('请输入 API 基础 URL，不能包含账号、查询参数或密钥')
 if v.endswith(('/responses','/messages','/chat/completions','/models')):raise ValueError('请填写基础 URL，去掉具体接口名')
 return v if urlsplit(v).path else v+'/v1'
def vault(p,op='read',key=''):
 account=hashlib.sha256((p['ref']+' '+endpoint(p['gateway'])).encode()).hexdigest()
 return subprocess.check_output([str(root/'provider-vault'),op,account],input=key.encode(),timeout=10).decode()

def selections(store):
 legacy=store.get('active','builtin')
 return {k:store.get('selected',{}).get(k,legacy) for k in ('codex','claude')}
