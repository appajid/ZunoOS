#!/usr/bin/env python3
"""Real isolated sockets exercise the root startup guard; no host services are altered."""
import os,grp,socket,subprocess,tempfile,threading,time
from pathlib import Path
repo=Path(__file__).resolve().parents[2];script=repo/'scripts/wayland-access-m104.sh';checks=0

def run(root,limit=1800,pid=None):
 return subprocess.run(['sh',str(script),str(root),str(limit),str(pid or os.getpid()),grp.getgrgid(os.getgid()).gr_name],capture_output=True,text=True,timeout=25)
def check(ok,name):
 global checks
 assert ok,name;checks+=1;print('M104_STARTUP_PASS',name,flush=True)
with tempfile.TemporaryDirectory(prefix='m104-startup-') as t:
 root=Path(t);ready=root/'ready';ready.mkdir();s=socket.socket(socket.AF_UNIX);s.bind(str(ready/'wayland-0'))
 r=run(ready);check(r.returncode==0 and 'checks=0' in r.stdout,'ready socket takes the immediate path');check((ready/'wayland-0').stat().st_mode&0o777==0o660,'existing socket permission policy retained');s.close()
 late=root/'late';late.mkdir();held=[]
 def bind_late():
  time.sleep(10.5);s=socket.socket(socket.AF_UNIX);s.bind(str(late/'wayland-0'));held.append(s)
 started=time.monotonic();thread=threading.Thread(target=bind_late);thread.start();r=run(late);thread.join();check(r.returncode==0 and time.monotonic()-started>=10.0,'socket later than the old ten-second deadline succeeds')
 for s in held:s.close()
 missing=root/'missing';missing.mkdir();r=run(missing,3);check(r.returncode!=0 and 'SOCKET_TIMEOUT' in r.stderr,'missing socket stops at a finite deadline')
 r=run(missing,pid=99999999);check(r.returncode!=0 and 'COMPOSITOR_EXITED' in r.stderr,'dead compositor fails promptly')
 r=run(missing,0);check(r.returncode!=0,'invalid retry bound rejected')
 linked=root/'linked';linked.mkdir();os.symlink(ready/'wayland-0',linked/'wayland-0');r=run(linked);check(r.returncode!=0 and 'SYMLINK_REJECTED' in r.stderr,'symlink socket is not accepted')
 alias=root/'alias';os.symlink(ready,alias);check(run(alias).returncode!=0,'symlink runtime directory rejected')
print('M104_STARTUP_VERIFIED checks='+str(checks),flush=True)
