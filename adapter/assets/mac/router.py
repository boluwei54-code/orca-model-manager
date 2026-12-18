"""One Codex app-server per Orca backend. Route Responses by exact model alias."""
import http.client, http.server, json, os, secrets, signal, subprocess, sys, tempfile, threading
from urllib.parse import urlsplit
from urllib.request import getproxies
from pathlib import Path
from providers import binary
from registry import models, actual, endpoint, secret, efforts, selected_effort
from model_adapters import AdapterError, adapter_for, clean_event, event_bytes, stream_events
from codex_catalog import catalog_args

MODELS = models('codex')
prefix = '/' + secrets.token_urlsafe(32)
proxy = urlsplit(getproxies().get('https',''))

def upstream(data, incoming, suffix, adapter=None):
    mid = data['model']
    headers = {'Content-Type':'application/json','Accept':'text/event-stream' if data.get('stream') else 'application/json'}
    if mid in MODELS:
        url = urlsplit(endpoint(mid))
        conn = (http.client.HTTPSConnection if url.scheme=='https' else http.client.HTTPConnection)(url.hostname,url.port,timeout=180)
        headers['Authorization'] = 'Bearer ' + secret(mid)
        model = actual(mid)
        body = (adapter or adapter_for(model)).request(data, model, (data.get('reasoning') or {}).get('effort'))
        return conn,url.path.rstrip('/')+suffix,headers,body
    if mid.startswith('ext-'):
        raise ValueError('Unavailable provider')
    if proxy.scheme=='http' and proxy.hostname:
        conn = http.client.HTTPSConnection(proxy.hostname,proxy.port or 80,timeout=180)
        conn.set_tunnel('chatgpt.com',443)
    else:
        conn = http.client.HTTPSConnection('chatgpt.com',timeout=180)
    for name in ('Authorization','ChatGPT-Account-Id','User-Agent','originator','session_id','OpenAI-Beta','x-codex-turn-state','x-codex-turn-metadata'):
        if incoming.get(name): headers[name] = incoming[name]
    return conn,'/backend-api/codex'+suffix,headers,data

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        suffix=self.path[len(prefix):]
        if not self.path.startswith(prefix) or suffix not in ('/responses','/responses/compact'):
            return self.send_error(404)
        if not self.headers.get('Authorization'):return self.send_error(401)
        conn=None
        started=False
        try:
            size=int(self.headers['Content-Length'])
            if not 0<size<=128*1024*1024:return self.send_error(413)
            raw=self.rfile.read(size)
            if self.headers.get('Content-Encoding')=='zstd':
                exe=next(p for p in ('/opt/homebrew/bin/zstd','/usr/local/bin/zstd') if os.path.isfile(p))
                raw=subprocess.check_output([exe,'-dc'],input=raw,stderr=subprocess.DEVNULL,timeout=10)
            data=json.loads(raw)
            external=data['model'] in MODELS
            # The response must use this request's tool aliases, never another thread's.
            adapter = adapter_for(actual(data['model'])) if external else None
            conn,path,headers,body=upstream(data,self.headers,suffix,adapter)
            conn.request('POST',path,json.dumps(body,ensure_ascii=False).encode(),headers)
            r=conn.getresponse()
            if 300<=r.status<400:return self.send_error(502)
            # An API gateway 401 must never trigger official credential refresh.
            self.send_response(400 if external and r.status in (401,403) else r.status)
            self.send_header('Content-Type',r.getheader('Content-Type','application/json'))
            self.end_headers()
            started=True
            stream=r.getheader('Content-Type','').startswith('text/event-stream')
            if external and r.status == 200:
                if not stream:
                    reply = clean_event({'response': json.loads(r.read())}, adapter)
                    self.wfile.write(json.dumps(reply['response']).encode())
                    return
                try:
                    for chunk in stream_events(r, adapter):
                        self.wfile.write(chunk)
                except (ValueError, TypeError, KeyError, http.client.HTTPException) as exc:
                    reason = str(exc) if isinstance(exc, AdapterError) else '上游流格式无效'
                    self.wfile.write(event_bytes(dict(type='error',code='invalid_response',message=reason)))
                return
            if not stream:
                self.wfile.write(r.read())
                return
            for line in r:
                self.wfile.write(line)
        except AdapterError as exc:
            if not started:
                self.send_response(400)
                self.send_header('Content-Type','application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error': {'message': str(exc)}}).encode())
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:
            if not started:self.send_error(400,'Model Manager routing failed')
        finally:
            if conn:conn.close()

def main():
    cli=binary('codex')
    config=Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))/'config.toml'
    source=config.read_text() if config.exists() else ''
    if not any(line.strip().replace(" ","") in ('model_provider="openai_https"', "model_provider='openai_https'") for line in source.splitlines()) or '[model_providers.openai_https]' not in source:
        import runpy
        runpy.run_path(str(Path(__file__).with_name('legacy.py')),run_name='__main__')
        return
    with tempfile.TemporaryDirectory(prefix='orca-codex-') as folder:
        custom=any(line.partition('=')[0].strip() == 'model_catalog_json' for line in source.splitlines())
        serve(cli,catalog_args(cli,folder,MODELS,custom))

def serve(cli,catalog):
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{srv.server_port}'+prefix
    args=[cli,*catalog,'-c','model_providers.openai_https.name="Orca Relay"','-c','model_provider="openai_https"','-c','model_providers.openai_https.base_url='+json.dumps(url),
          '-c','model_providers.openai_https.supports_websockets=false',*sys.argv[1:]]
    proc=subprocess.Popen(args,stdin=-1,stdout=-1,text=True,bufsize=1)
    pending=set()
    def forward():
        for line in sys.stdin:
            m=json.loads(line)
            if not catalog and m.get('method')=='model/list':pending.add(m['id'])
            proc.stdin.write(line)
            proc.stdin.flush()
        proc.stdin.close()
    threading.Thread(target=forward,daemon=True).start()
    signal.signal(signal.SIGTERM,lambda *_:proc.terminate())
    try:
        for line in proc.stdout:
            m=json.loads(line)
            if not m.get('method') and m.get('id') in pending:
                pending.discard(m['id'])
                d=m.get('result') or {}
                if 'data' in d and not d.get('nextCursor'):
                    for mid,label in MODELS.items():
                        adapter = adapter_for(actual(mid))
                        modalities = ['text','image'] if adapter.levels and adapter.images else ['text']
                        d['data'].append(dict(id=mid,model=mid,displayName='Codex · '+label,hidden=False,isDefault=False,
                            description='API · 会发送当前上下文及工具结果',inputModalities=modalities,supportsPersonality=False,
                            defaultReasoningEffort=selected_effort(mid,None) or 'medium',
                            supportedReasoningEfforts=[dict(reasoningEffort=x,description=x.title()) for x in efforts(mid)]))
                line=json.dumps(m)+'\n'
            sys.stdout.write(line)
            sys.stdout.flush()
    finally:
        if proc.poll() is None:proc.terminate()
        srv.server_close()

if __name__=='__main__':main()
