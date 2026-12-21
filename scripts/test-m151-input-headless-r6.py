from pathlib import Path
import sys,os,socket,subprocess,time,json,signal,stat
arch=sys.argv[1];sdk=Path('/var/tmp/zuno-compiler.m4-'+arch);E=Path('evidence/m15.1-r6');personal=sdk/'var/lib/zuno-user';runtime=sdk/'run/zuno';assert not personal.exists() and not runtime.exists()
for p in [personal,runtime]:p.mkdir(mode=0o700);os.chown(p,996,988)
pref=personal/'.keyboard-layout';endpoint=runtime/'keyboard.sock';counter=0;process=None

def start(expect=True):
 global process,counter
 counter+=1;log=E/f'{arch}-r6-headless-{counter}.log';fd=os.open(log,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 def child():
  os.chroot(sdk);os.chdir('/');os.setgroups([]);os.setgid(988);os.setuid(996)
 args=['/usr/bin/weston','--backend=headless','--renderer=pixman','--shell=kiosk-shell.so','--idle-time=0','--modules=/out-m151-input-module-r6/keyboard.so','--log=/tmp/zuno-input-headless.log']
 process=subprocess.Popen(args,preexec_fn=child,env={'HOME':'/tmp','XDG_RUNTIME_DIR':'/run/zuno','PATH':'/usr/bin:/bin'},stdout=fd,stderr=fd);os.close(fd)
 deadline=time.monotonic()+30
 if not expect:
  assert process.wait(timeout=30)!=0
  return
 while True:
  if process.poll() is not None:raise AssertionError((process.returncode,(sdk/'tmp/zuno-input-headless.log').read_text()))
  if endpoint.exists():
   try:
    if request(b'G').startswith(b'OK\t'):break
   except (OSError,AssertionError):pass
  assert time.monotonic()<deadline;time.sleep(.05)

def stop(hard=False):
 if process and process.poll() is None:process.send_signal(signal.SIGKILL if hard else signal.SIGTERM);process.wait(timeout=20)

def request(command,uid=996,stall=False):
 read,write=os.pipe();pid=os.fork()
 if pid==0:
  os.close(read)
  try:
   os.setgroups([]);os.setgid(988);os.setuid(uid);s=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET);s.settimeout(5);s.connect(str(endpoint))
   if not stall:s.sendall(command)
   try:result=s.recv(64)
   except (ConnectionResetError,BrokenPipeError):result=b''
   s.close();os.write(write,result or b'CLOSED')
  except PermissionError:os.write(write,b'DENIED')
  except (BrokenPipeError,ConnectionResetError):os.write(write,b'CLOSED')
  except BaseException as e:os.write(write,('ERROR '+repr(e)).encode())
  os.close(write);os._exit(0)
 os.close(write);data=os.read(read,4096);os.close(read);_,status=os.waitpid(pid,0);assert status==0;return data
try:
 start();assert request(b'G')==b'OK\t0\n'
 for i in range(6):
  assert request(b'S'+str(i).encode())==f'OK\t{i}\n'.encode();st=pref.stat();assert pref.read_bytes()==str(i).encode() and stat.S_IMODE(st.st_mode)==0o600 and st.st_uid==996 and st.st_nlink==1
 assert request(b'G',993)==b'DENIED';assert request(b'G',0)==b'CLOSED'
 for wire in [b'',b'S6',b'S-1',b'S0extra',b'G\n',b'X',b'S0'*512]:
  if not wire:continue
  assert request(wire)==b'ERR\n' and pref.read_bytes()==b'5'
 started=time.monotonic();assert request(b'',stall=True)==b'CLOSED';assert 1.5<time.monotonic()-started<5
 saved=pref.read_bytes();pref.unlink();outside=personal/'outside';outside.write_bytes(b'preserve');os.chown(outside,996,988);pref.symlink_to('outside');assert request(b'S1')==b'ERR\n' and outside.read_bytes()==b'preserve';pref.unlink();os.mkfifo(pref,0o600);os.chown(pref,996,988);assert request(b'S1')==b'ERR\n';pref.unlink();pref.mkdir();os.chown(pref,996,988);assert request(b'S1')==b'ERR\n';pref.rmdir();assert request(b'S5')==b'OK\t5\n'
 stop();start();assert request(b'G')==b'OK\t5\n';stop(hard=True);assert endpoint.exists();start();assert request(b'G')==b'OK\t5\n';stop();assert not endpoint.exists()
 # A regular file at the endpoint must never be replaced as stale socket data.
 endpoint.write_bytes(b'preserve endpoint');os.chown(endpoint,996,988);start(expect=False);assert endpoint.read_bytes()==b'preserve endpoint';endpoint.unlink()
 (E/f'{arch}-r6-headless-protocol.json').write_text(json.dumps({'result':'verified','real_Weston_headless':True,'uid996_all_six_selections':True,'private_pref_modes_owner':True,'uid993_path_denied':True,'root_peer_refused':True,'invalid_oversized_commands_refused':True,'idle_client_2sec_expiry':True,'preference_symlink_FIFO_directory_refused':True,'cold_process_persistence':True,'SIGKILL_stale_socket_recovery':True,'regular_endpoint_preserved':True,'scope':'headless compositor protocol/ownership/lifecycle, not target seat or hardware input'},indent=2)+'\n')
 # Only remove the two fixture directories created by this script, after proof.
 import shutil
 shutil.rmtree(personal);shutil.rmtree(runtime)
 print('INPUT_REAL_WESTON_PROTOCOL_PASS',arch,flush=True)
finally:
 stop()
 if (sdk/'tmp/zuno-input-headless.log').exists():(E/f'{arch}-r6-headless-weston-final.log').write_bytes((sdk/'tmp/zuno-input-headless.log').read_bytes())
