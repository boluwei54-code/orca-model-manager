#!/usr/bin/python3
import sys,os,shutil,subprocess,json,tempfile,getpass,re,ast
from pathlib import Path
from urllib.parse import urlsplit
os.umask(0o077)
skill=Path(__file__).resolve().parents[1]
assets=skill/'assets/mac'
home=Path.home()
base=home/'.orca'
targets={'codex':str(base/'deepseek/codex-router'),'claude':str(base/'deepseek/claude-both')}
def cli(name,paths):
 for p in [*paths,shutil.which(name)]:
  if p and os.access(p,os.X_OK) and Path(p).is_file() and not any(x in str(p) for x in ("'",'\\','\n')):
   return str(p)
 sys.exit('未找到 '+name+'，请先安装并确认终端能运行该命令。')
def build(root,gateway):
 host=urlsplit(gateway)
 if not re.fullmatch(r'https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?',gateway) or not host.hostname or host.port==0:
  sys.exit('请填写网关根地址，不带路径或密钥')
 codex=cli('codex',['/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex','/Applications/Codex.app/Contents/Resources/codex'])
 claude=cli('claude',[home/'.local/bin/claude'])
 code=root/'deepseek';models=root/'models'
 for folder in (code,models,code/'state',code/'home'):folder.mkdir()
 for src in assets.iterdir():
  if not src.is_file() or src.name.startswith('.'):continue
  dest=(models if src.name in ('vault.c','config.json') else code)/src.name
  text=src.read_text().replace('__GATEWAY__',gateway).replace('__CODEX__',codex).replace('__CLAUDE__',claude)
  if src.suffix=='.py' or src.name=='claude-both':ast.parse(text)
  dest.write_text(text)
  if text.startswith('#!'):dest.chmod(0o700)
 (code/'home/config.toml').write_text('model_provider="deepseek"\nsandbox_mode="workspace-write"\napproval_policy="on-request"\n[model_providers.deepseek]\nname="DeepSeek"\nbase_url="'+gateway+'/v1"\nwire_api="responses"\nenv_key="DEEPSEEK_API_KEY"\nrequires_openai_auth=false\n')
 subprocess.run(['clang','-Wno-deprecated-declarations',str(models/'vault.c'),'-framework','Security','-o',str(models/'vault')],check=True)
 subprocess.run(['clang','-Wno-deprecated-declarations',str(code/'provider.c'),'-framework','Security','-framework','CoreFoundation','-o',str(code/'provider-vault')],check=True)
 (code/'provider-vault').chmod(0o700)
 (models/'vault').chmod(0o700)
 for binary in (codex,claude):subprocess.run([binary,'--version'],check=True,timeout=15)
def setup():
 action=sys.argv[1] if len(sys.argv)>1 else 'install'
 if action=='check':
  with tempfile.TemporaryDirectory() as t:build(Path(t),'https://example.invalid')
  print('离线预检通过，未访问钥匙串或改动 Orca。');return
 if action not in ['install','off','on']:sys.exit('install | check | off | on')
 sys.path.insert(0,str(assets))
 from runtime import call
 def settings():return call('settings.get',{})['settings']['agentCmdOverrides']
 def change(k,v):
  call('settings.mutateAgentLaunch',dict(type='command',agent=k,value=v))
  if settings().get(k,'')!=v:raise RuntimeError('Orca 启动器写入验证失败')
 old=settings()
 if any(old.get(k) not in (None,'',v) for k,v in targets.items()):sys.exit('存在其他自定义启动器，未覆盖')
 if action=='install':
  if not sys.stdin.isatty():sys.exit('请在本机交互终端运行，不要把密钥发送给助手。')
  base.mkdir(exist_ok=True)
  if any((base/k).exists() for k in ('models','deepseek')):sys.exit('发现已有目录，请先检查版本，不覆盖。')
  gateway=input('输入可信网关根地址（不含 /v1）> ').strip().rstrip('/')
  if gateway.startswith('http://') and input('HTTP 明文传输密钥和对话，限可信网络。确认输入 YES > ')!='YES':sys.exit('已取消')
  with tempfile.TemporaryDirectory(dir=base) as t:
   stage=Path(t);build(stage,gateway)
   key=getpass.getpass('本机 DeepSeek 网关密钥（隐藏输入）> ').strip().encode()
   if not key:sys.exit('已取消')
   vault=str(stage/'models/vault')
   subprocess.run([vault,'import'],input=key,check=True)
   if subprocess.check_output([vault,'read'])!=key:sys.exit('钥匙串验证失败')
   del key
   for k in ('models','deepseek'):(stage/k).rename(base/k)
 if action!='off' and any(not os.access(v,os.X_OK) for v in targets.values()):sys.exit('缺少启动器')
 changed=[]
 try:
  for k,v in targets.items():
   if action=='off' and old.get(k)!=v:continue
   changed.append(k);change(k,'' if action=='off' else v)
 except BaseException:
  for k in reversed(changed):change(k,old.get(k,''))
  raise
 print('已恢复默认入口' if action=='off' else '已启用。请新建聊天，旧会话需重新启动后台。')
if __name__=='__main__':setup()
