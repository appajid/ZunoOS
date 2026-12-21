#!/usr/bin/env python3
"""Linux builder integration: real socket activation, peer credentials and hostile request frames."""
import os,socket,subprocess,tempfile,json,signal
from pathlib import Path
import argparse
p=argparse.ArgumentParser();p.add_argument('sdk',type=Path);a=p.parse_args()
assert os.geteuid()==0
with tempfile.TemporaryDirectory(prefix='zuno-controls-test-',dir='/tmp') as t:
 os.chmod(t,0o755);path=t+'/sock';listener=socket.socket(socket.AF_UNIX);listener.bind(path);os.chmod(path,0o666);listener.listen(8)
 def setup():
  os.dup2(listener.fileno(),3);os.set_inheritable(3,True);os.environ['LISTEN_FDS']='1';os.environ['LISTEN_PID']=str(os.getpid())
 proc=subprocess.Popen(['/usr/sbin/chroot',str(a.sdk),'/src-controls/target/release/zuno-controls'],pass_fds=(listener.fileno(),),preexec_fn=setup)
 checks=[]
 def request(data,uid):
  r,w=os.pipe();pid=os.fork()
  if pid==0:
   os.close(r)
   try:
    os.setgid(uid);os.setuid(uid);s=socket.socket(socket.AF_UNIX);s.settimeout(5);s.connect(path)
    if uid==996:s.sendall(data)
    response=b''
    while True:
     b=s.recv(4096)
     if not b:break
     response+=b
    os.write(w,response)
   except BaseException as e:os.write(w,('TEST_ERROR '+str(e)).encode())
   os._exit(0)
  os.close(w);response=os.read(r,16384);os.close(r);os.waitpid(pid,0);return response
 try:
  for uid in [0,993]:
   r=request(b'STATUS\n',uid);assert r==b'ERR\nAccess denied\n',(uid,r);checks.append('peer-denied-'+str(uid))
  for data in [b'VOLUME\t101\n',b'POWER\tpoweroff\n',b'WINDOWS\t/bin/sh\n',b'WIFI\t../../tmp\t61\t62\n',b'WIFI\tlo\tc3a961\t61\n',b'STATUS\textra\n']:
   r=request(data,996);assert r.startswith(b'ERR\n'),r;checks.append('malformed-request-denied')
  assert proc.poll() is None,'broker crashed'
  print(json.dumps({'result':'passed','checks':checks,'sdk':str(a.sdk)}))
 finally:proc.terminate();proc.wait(timeout=10)
