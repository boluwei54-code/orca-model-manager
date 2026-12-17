import sys,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from registry import api,actual,default,secret
from providers import binary,root
cli=binary('codex')
for k in ('OPENAI_API_KEY','OPENAI_BASE_URL','CODEX_API_KEY','CODEX_THREAD_ID'):
 os.environ.pop(k,None)
os.environ.update(CODEX_HOME=str(root/'home'),DEEPSEEK_API_KEY=secret())
os.execv(cli,[cli,'-c','model_providers.deepseek.base_url='+json.dumps(api),'-c','model='+json.dumps(actual(default)),*sys.argv[2:]])
