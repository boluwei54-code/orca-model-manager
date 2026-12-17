import os,json,sys
from registry import api,actual,default,secret,models
if sys.argv[1]=='models':
 print(list(models('codex')))
else:
 os.environ['DEEPSEEK_API_KEY']=secret()
 os.execv(os.path.expanduser('~/.orca/deepseek/launch'),['launch','-c','model_providers.deepseek.base_url='+json.dumps(api),'-c','model='+json.dumps(actual(default)),*sys.argv[2:]])
