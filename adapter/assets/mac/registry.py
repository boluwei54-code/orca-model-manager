import providers,os,hashlib,json,re
from model_adapters import adapter_for
store=providers.load()
client=os.environ.pop('ORCA_MODEL_CLIENT','codex')
active=os.environ.pop('ORCA_ROUTE_PROVIDER',None) or next(iter(store['byClient'][client]))
items=store['byClient'][client]
def fingerprint(pid):
 return hashlib.sha256(json.dumps(items[pid],sort_keys=True).encode()).hexdigest()
if os.getenv('ORCA_EXPECT_PROVIDER',fingerprint(active))!=fingerprint(active):
 raise ValueError('Provider changed. Start new chat')
routes={}
labels={}
for pid in items:
 p=items[pid]
 if not p.get('apiKey'):continue
 for r in p['models']:
  if client not in r['clients']:continue
  alias='ext-'+p['ref'][:12]+'-'+r['id']
  if alias in routes or not re.fullmatch(r'[A-Za-z0-9._:/-]+',alias):raise ValueError('Invalid model')
  routes[alias]=(pid,r['id'])
  labels[alias]=p['name']+' · '+r['label']
default=next(k for k,(pid,m) in routes.items() if pid==active)
def models(k):
 if k!=client:raise ValueError('Unexpected client')
 return labels.copy()
def actual(mid):return routes[mid][1]
def owner(mid):return routes[mid][0]
def endpoint(mid):return providers.endpoint(items[owner(mid)]['gateway'])
def secret(mid=default):
 pid=owner(mid)
 p=providers.load()['byClient'][client].get(pid)
 if p!=items[pid]:raise ValueError('Provider changed. Start new chat')
 return providers.vault(p)
api=endpoint(default)

def efforts(mid):
 return list(adapter_for(actual(mid)).levels or ('medium',))

def selected_effort(mid,value):
 return adapter_for(actual(mid)).effort(value)
