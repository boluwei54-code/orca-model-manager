import socket,json,os,uuid,sys
r=json.load(open(os.path.expanduser('~/Library/Application Support/orca/orca-runtime.json')))
def call(method,params):
 with socket.socket(socket.AF_UNIX) as s:
  s.settimeout(4)
  s.connect(r['transports'][0]['endpoint'])
  s.sendall((json.dumps(dict(id=str(uuid.uuid4()),authToken=r['authToken'],method=method,params=params))+'\n').encode())
  d=json.loads(s.makefile().readline())
  if not d.get('ok'):sys.exit(str(d.get('error'))[:320])
  return d['result']
