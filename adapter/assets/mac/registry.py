import providers,os,hashlib,json,re
store=providers.load()
client=os.environ.pop('ORCA_MODEL_CLIENT','codex')
active=os.environ.pop('ORCA_ROUTE_PROVIDER',None) or store['selected'][client]
items=store['items']
def fingerprint(pid):
 return hashlib.sha256(json.dumps(items[pid],sort_keys=True).encode()).hexdigest()
if os.getenv('ORCA_EXPECT_PROVIDER',fingerprint(active))!=fingerprint(active):
 raise ValueError('Provider changed. Start new chat')
routes={}
labels={}
for pid in dict.fromkeys([active,*items]):
 p=items[pid]
 if not p.get('apiKey'):continue
 for r in p['models']:
  if client not in r['clients']:continue
  alias='ext-'+p['ref'][:12]+'-'+r['id']
  if alias in routes or not re.fullmatch(r'[A-Za-z0-9._:/-]+',alias):raise ValueError('Invalid model')
  routes[alias]=(pid,r['id'])
  labels[alias]=p['name']+' · '+r['label']
default=next(k for k,(pid,m) in routes.items() if m==items[pid]['default'])
def models(k):
 if k!=client:raise ValueError('Unexpected client')
 return labels.copy()
def actual(mid):return routes[mid][1]
def owner(mid):return routes[mid][0]
def endpoint(mid):return providers.endpoint(items[owner(mid)]['gateway'])
def secret(mid=default):
 pid=owner(mid)
 p=providers.load()['items'].get(pid)
 if p!=items[pid]:raise ValueError('Provider changed. Start new chat')
 return providers.vault(p)
api=endpoint(default)

def efforts(mid):
 name=actual(mid).lower()
 if name.startswith('glm-5.3'):return ['low','high','max']
 if name.startswith(('deepseek-v4.1-flash','kimi-k3.1-pro')):return ['low','medium','high','xhigh']
 return ['medium']

def selected_effort(mid,value):
 levels=efforts(mid)
 if value in levels:return value
 if levels==['medium']:return None
 return 'medium' if 'medium' in levels else 'high'
