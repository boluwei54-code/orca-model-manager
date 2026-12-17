import providers,os,hashlib,json,re
store=providers.load()
active=store['selected'][os.environ.pop('ORCA_MODEL_CLIENT','codex')]
profile=cfg=store['items'][active]
url=cfg['gateway']
api=providers.endpoint(url)
stamp=hashlib.sha256(json.dumps(cfg,sort_keys=True).encode()).hexdigest()
if os.getenv('ORCA_EXPECT_PROVIDER',stamp)!=stamp:raise ValueError('Provider changed. Start new chat')
prefix='ext-'+profile['ref'][:12]+'-' if profile else ''
def actual(mid):
 if prefix and not mid.startswith(prefix):raise ValueError('Provider changed')
 return mid[len(prefix):]
default=prefix+cfg['default']
def models(client):
 rows=[r for r in cfg['models'] if client in r['clients']]
 result={prefix+r['id']:(profile['name']+' · ' if profile else '')+r['label'] for r in rows}
 if len(result)!=len(rows) or default not in result or not all(re.fullmatch(r'[A-Za-z0-9._:/-]+' if profile else r'deepseek-[A-Za-z0-9._-]+',v) for v in result):
  raise ValueError('Invalid or duplicate model')
 return result
def secret():
 return providers.vault(profile)
