from pathlib import Path
import subprocess,tempfile,time,socket,json,hashlib,sys
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
E=Path('evidence/a2.4-r3');a=sys.argv[1];mode=sys.argv[2];assert a in ['arm64','amd64'];assert mode in ['normal','cold'];arm=a=='arm64';D=Path(f'build/a24-r3-{a}').resolve();tag=a+'-'+mode;log=E/(tag+'.serial.log');assert not log.exists()
image=D/'normal.img'
credentials=json.loads(Path('config/a24-credentials.local.json').read_text())[a]
login_password=credentials['login']
assert image.is_file()
with tempfile.TemporaryDirectory(prefix='zuno-a22-') as td:
 t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 if mode=='diagnostic':cmd+=['-fsdev',f'local,id=tools,path={D}/tools-v10,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=tools,mount_tag=m147tools','-fsdev',f'local,id=bundles,path={D}/bundles,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=bundles,mount_tag=m9bundles']
 if arm:
  v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
 p=q=port=None
 def text():return log.read_text(errors='replace')
 def wait(marker,seconds=150,count=1):
  end=time.monotonic()+seconds
  while text().count(marker)<count:
   assert 'A22_AGENT_FAILURE=' not in text(),'diagnostic agent failed before '+marker
   assert p.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
 def fresh(marker,action,seconds=150):
  n=text().count(marker);action();wait(marker,seconds,n+1)
 def click(x,y):
  q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]});time.sleep(.15);q.click(x,y)
 def shot(label):
  time.sleep(.5);f=E/(tag+'-'+label+'.ppm');q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
 def typing(s):
  for c in s:
   if c.isupper():chord(q,'shift',c.lower())
   else:q.key({' ':'spc','.':'dot','-':'minus'}.get(c,c))
 def wait_fade():
  end=time.monotonic()+30
  while text().rfind('ZUNO_A22 FADE_IN_COMPLETE')<text().rfind('ZUNO_M110 UNLOCKED'):
   assert p.poll() is None and time.monotonic()<end,'desktop fade did not complete';time.sleep(.05)
 def login():
  unlocked=text().count('ZUNO_M110 UNLOCKED');painted=text().count('ZUNO_M8 SKIN_PUBLISH');typing(login_password);fresh('LOGIN_ACTIVE',lambda:q.key('ret'));wait('ZUNO_M8 SKIN_PUBLISH',count=painted+1);wait('ZUNO_M110 UNLOCKED',count=unlocked+1);wait_fade();time.sleep(.15)
 def greeter_after_cleanup():
  end=time.monotonic()+90
  while text().rfind('GREETER_FRAME')<text().rfind('CLEANUP_COMPLETE') or 'GREETER_FRAME' not in text():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
  time.sleep(.5)
 def signout():
  n=text().count('GREETER_READY');clean=text().count('CLEANUP_COMPLETE')
  chord(q,'alt','f');q.key('end');fresh('SESSION_LOGOUT',lambda:q.key('ret'));wait('CLEANUP_COMPLETE',count=clean+1);wait('GREETER_READY',count=n+1);greeter_after_cleanup()
 def agent(command,marker):fresh(marker,lambda:port.sendall((command+'\n').encode()))
 try:
  with log.open('xb') as out:
   p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out)
   end=time.monotonic()+60
   while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
   q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'));port.settimeout(.2)
   wait('Enter passphrase for ',1200)
   if mode=='normal':
    for n,fixture in enumerate(['M12UserUnlockPassword','M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef'],1):
     for c in fixture+'\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.01)
     wait('Enter passphrase for ',1200,n+1)
   for c in credentials['disk' if mode=='normal' else 'recovery']+'\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.01)
   wait('GREETER_FRAME');shot('initial-signin')
   initial=text();assert 'SESSION_ADMITTED' not in initial and 'ZUNO_DESKTOP PAGE' not in initial and 'AUTH_SUCCESS' not in initial and 'SKIN_PUBLISH' not in initial
   wait('ZUNO_M9 HEALTHY slot=A')
   if mode=='diagnostic':
    wait('A22_AGENT_READY');agent('PRELOGIN','A22_PRELOGIN_DENIED');agent('DUMP','A22_DUMP_END')
   typing('wrong123');fresh('AUTH_DENIED',lambda:q.key('ret'));shot('initial-denied');q.key('esc')
   typing('M12LoginPassword42');fresh('AUTH_DENIED',lambda:q.key('ret'));q.key('esc')
   if mode=='diagnostic':
    for action,marker in [('LOCK_ACCOUNT','A22_ACCOUNT_LOCKED'),('EXPIRE_ACCOUNT','A22_ACCOUNT_EXPIRED')]:
     agent(action,marker);typing(login_password);fresh('AUTH_DENIED',lambda:q.key('ret'));agent('RESTORE_ACCOUNT','A22_ACCOUNT_ORIGINAL_RESTORED');q.key('esc')
   login();shot('home');fresh('ZUNO_M148 SYSTEM_SNAPSHOT valid=1',lambda:q.key('f12'));q.key('esc')
   if mode=='cold':
    fresh('ZUNO_DESKTOP PAGE id=1',lambda:click(408,740));chord(q,'ctrl','f');typing('a22-persistence.txt');wait('matches=1');q.key('ret');fresh('DOCUMENT_OPEN bytes=16',lambda:q.key('ret'));shot('persisted-note');click(356,740)
   elif mode=='normal':
    fresh('ZUNO_DESKTOP PAGE id=1',lambda:click(408,740));chord(q,'ctrl','n');typing('a22-persistence.txt');q.key('tab');typing('A22 saved safely');fresh('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'));click(356,740)
   fresh('role=settings width=800 height=680 maximized=0 activated=1',lambda:click(460,740));fresh('role=settings width=1024 height=768 maximized=1',lambda:q.key('f10'))
   settings_focus=text().count('role=settings width=1024 height=768 maximized=1 activated=1');fresh('M5_PICKER_REQUEST',lambda:q.key('o'));wait('role=picker');time.sleep(.7);fresh('FILE_READ opened=',lambda:q.key('ret'));wait('role=settings width=1024 height=768 maximized=1 activated=1',count=settings_focus+1);shot('document-grant')
   if mode=='diagnostic':agent('BASELINE','A22_BASELINE');agent('DUPLICATE','A22_DUPLICATE_REFUSED')
   fresh('role=settings width=800 height=680',lambda:q.key('f10'));fresh('ZUNO_DESKTOP PAGE id=0',lambda:click(356,740));time.sleep(.5)
   fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'));shot('locked');typing('wrong123');fresh('AUTH_DENIED',lambda:q.key('ret'));q.key('esc');unlocked=text().count('ZUNO_M110 UNLOCKED');typing(login_password);fresh('AUTH_SUCCESS',lambda:q.key('ret'));wait('ZUNO_M110 UNLOCKED',count=unlocked+1);wait_fade()
   if mode=='diagnostic':
    agent('LOCK_IDENTITY','A22_LOCK_OWNER_UNCHANGED');agent('RESOURCE','A22_OWNER_PSS_KIB');time.sleep(3)
    agent('ADD_CHILD','A22_APP_CHILD')
    agent('HOLD_BUS','A22_OLD_BUS_CONNECTED');agent('HOLD_PORTAL','A22_OLD_PORTAL_PENDING');wait('M5_PICKER_REQUEST',count=2)
    # Dismiss the trusted picker and Settings with their normal controls; a
    # separate pending portal client remains until the lifetime is torn down.
    agent('HIDE_PICKER','A22_PICKER_HIDDEN');fresh('ZUNO_DESKTOP PAGE id=0',lambda:click(356,740));time.sleep(.5)
   if mode=='normal':
    for cycle in range(1,4):
     signout();shot('repeat-signin-'+str(cycle));login()
     fresh('role=settings width=800 height=680 maximized=0 activated=1',lambda:click(460,740))
     focus=text().count('role=settings width=800 height=680 maximized=0 activated=1')
     fresh('M5_PICKER_REQUEST',lambda:q.key('o'));wait('role=picker');time.sleep(.7);fresh('FILE_READ opened=',lambda:q.key('ret'))
     wait('role=settings width=800 height=680 maximized=0 activated=1',count=focus+1)
     fresh('ZUNO_DESKTOP PAGE id=0',lambda:click(356,740))
     fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'))
     unlocked=text().count('ZUNO_M110 UNLOCKED');typing(login_password);fresh('AUTH_SUCCESS',lambda:q.key('ret'));wait('ZUNO_M110 UNLOCKED',count=unlocked+1);wait_fade()
     print('A23_REPEAT_CYCLE_PASS',a,cycle,flush=True)
   signout();shot('after-logout')
   if mode=='diagnostic':
    agent('LOGGED_OUT','A22_OLD_PROCESSES_AND_CONNECTIONS_CLEARED');agent('DUMP','A22_DUMP_END')
   login()
   if mode=='diagnostic':
    agent('RELOGIN','A22_FRESH_GENERATION')
    fresh('role=settings width=800 height=680 maximized=0 activated=1',lambda:click(460,740));agent('KILL_APP','A22_APP_KILLED');time.sleep(1);fresh('role=settings width=800 height=680 maximized=0 activated=1',lambda:click(460,740));fresh('ZUNO_DESKTOP PAGE id=0',lambda:click(356,740));time.sleep(.5)
    n=text().count('GREETER_READY');clean=text().count('CLEANUP_COMPLETE');agent('KILL_LAUNCHER','A22_LAUNCHER_KILLED');wait('CLEANUP_COMPLETE',count=clean+1);wait('GREETER_READY',count=n+1);greeter_after_cleanup();agent('CHECK_RESET','A22_RESET_IS_CLOSED');shot('launcher-loss-signin');login()
    n=text().count('GREETER_READY');clean=text().count('CLEANUP_COMPLETE');agent('KILL_OWNER','A22_OWNER_KILLED');wait('CLEANUP_COMPLETE',count=clean+1);wait('GREETER_READY',count=n+1);greeter_after_cleanup();agent('CHECK_RESET','A22_RESET_IS_CLOSED');shot('owner-loss-signin');login()
    n=text().count('GREETER_READY');clean=text().count('CLEANUP_COMPLETE');agent('RESTART_COMPOSITOR','A22_COMPOSITOR_RESTART_REQUESTED');wait('CLEANUP_COMPLETE',count=clean+1);wait('GREETER_READY',count=n+1);greeter_after_cleanup();agent('CHECK_RESET','A22_RESET_IS_CLOSED');login()
    agent('MASK_CLEANUP','A22_CLEANUP_FAULT_ARMED');chord(q,'alt','f');q.key('end');fresh('SESSION_LOGOUT',lambda:q.key('ret'));wait('ZUNO_A22 CLEANUP_FAILED');agent('CHECK_FAILED','A22_FAILED_CLEANUP_REFUSES_ADMISSION');n=text().count('GREETER_READY');agent('RECOVER','A22_RECOVERY_REQUESTED');wait('GREETER_READY',count=n+1);login();shot('recovered-home');port.sendall(b'SHUTDOWN\n')
   else:
    fresh('ZUNO_DESKTOP PAGE id=5',lambda:click(668,740));click(450,210);click(100,320)
   p.wait(timeout=150);assert p.returncode==0
  s=text();assert all(value not in s for value in credentials.values()),'credential leak in serial'
  if mode=='normal':assert s.count('No key available with this passphrase.')==2
  assert 'reboot: Power down' in s and 'BUG: finalizing a layer' not in s
  if mode!='diagnostic':assert 'A22_AGENT_READY' not in s and 'M147_DIAGNOSTIC_TOOLS' not in s
  (E/(tag+'-runtime.json')).write_text(json.dumps({'result':'verified','arch':a,'mode':mode,'command':cmd,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'controller_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},indent=2)+'\n');print('A24_DESKTOP_PASS',tag,flush=True)
 except BaseException:
  if mode=="diagnostic" and port and "A22_AGENT_FAILURE=" not in text():
   try:agent("DUMP","A22_DUMP_END")
   except Exception:pass
  if p and p.poll() is None and q:
   try:shot('failure')
   except Exception:pass
  raise
 finally:
  if p and p.poll() is None and q:
   if mode=='diagnostic' and port and 'A22_AGENT_FAILURE=' not in text():
    try:port.sendall(b'SHUTDOWN\n');p.wait(timeout=60)
    except Exception:pass
   if p.poll() is None:
    q.execute('system_powerdown')
    try:p.wait(timeout=30)
    except subprocess.TimeoutExpired:q.execute('quit');p.wait(timeout=10)
  if port:port.close()
  if q:q.close()
