from pathlib import Path
import subprocess,tempfile,time,json,sys,hashlib
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
arch,mode=sys.argv[1:];assert arch in ['arm64','amd64'] and mode in ['normal','cold'];arm=arch=='arm64';E=Path('evidence/a3.2-cleanup-r1');D=Path('build/a32cleanup-r1-'+arch).resolve();image=D/'normal.img';assert image.is_file();log=E/(arch+'-'+mode+'.serial.log');assert not log.exists();credentials=json.loads(Path('config/a24-credentials.local.json').read_text())[arch]
if mode=='cold':assert (E/(arch+'-normal-runtime.json')).exists()
with tempfile.TemporaryDirectory(prefix='zuno-a31-') as td:
 t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 if arm:
  v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
 p=q=None
 def text():return log.read_text(errors='replace')
 def wait(marker,count=1,seconds=180):
  end=time.monotonic()+seconds
  while text().count(marker)<count:assert p.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
 def fresh(marker,action):n=text().count(marker);action();wait(marker,n+1)
 def typing(s):
  for c in s:
   if c.isupper():chord(q,'shift',c.lower())
   else:q.key({' ':'spc','.':'dot','-':'minus'}.get(c,c))
 def click(x,y):
  q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]});time.sleep(.15);q.click(x,y)
 def shot(label):
  time.sleep(1)
  f=E/(arch+'-'+mode+'-'+label+'.ppm');q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
 def fade():
  end=time.monotonic()+30
  while text().rfind('ZUNO_A22 FADE_IN_COMPLETE')<text().rfind('ZUNO_M110 UNLOCKED'):assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
 def login(new_session=True):
  unlocked=text().count('ZUNO_M110 UNLOCKED');painted=text().count('SKIN_PUBLISH');typing(credentials['login']);fresh('LOGIN_ACTIVE',lambda:q.key('ret'))
  if new_session:wait('SKIN_PUBLISH',painted+1)
  wait('ZUNO_M110 UNLOCKED',unlocked+1);fade();time.sleep(.15)
 try:
  with log.open('xb') as out:
   p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out)
   end=time.monotonic()+60
   while q is None:
    assert p.poll() is None and time.monotonic()<end
    if (t/'qmp').exists():
     try:q=QMP(t/'qmp')
     except (FileNotFoundError,ConnectionRefusedError):pass
    if q is None:time.sleep(.1)
   if mode=='wrong-keys':
    for n in range(1,4):
     wait('Enter passphrase for ',n,1200);p.stdin.write(b'A31WrongDiskCredential42\n');p.stdin.flush()
   elif mode!='damaged':
    wait('Enter passphrase for ',seconds=1200);p.stdin.write((credentials['disk' if mode=='normal' else 'recovery']+'\n').encode());p.stdin.flush()
    wait('GREETER_FRAME');shot('signin');assert 'SESSION_ADMITTED' not in text() and 'SKIN_PUBLISH' not in text()
    wait('ZUNO_M9 HEALTHY slot=A');typing('M12LoginPassword42');fresh('AUTH_DENIED',lambda:q.key('ret'));q.key('esc');login()
    fresh('ZUNO_DESKTOP PAGE id=1',lambda:chord(q,'ctrl','1'))
    if mode=='normal':
     chord(q,'ctrl','n');typing('a32-persistence.txt');q.key('tab');typing('A32 saved safely');fresh('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'));shot('saved-note')
    else:
     chord(q,'ctrl','f');typing('a32-persistence.txt');wait('matches=1');q.key('ret');fresh('DOCUMENT_OPEN bytes=16',lambda:q.key('ret'));shot('persisted-note')
    q.key('esc');q.key('esc')
    fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'));typing('wrong123');fresh('AUTH_DENIED',lambda:q.key('ret'));q.key('esc');login(False)
    old=text().count('GREETER_FRAME');chord(q,'alt','f');q.key('end');fresh('SESSION_LOGOUT',lambda:q.key('ret'));wait('GREETER_FRAME',old+1);wait('CLEANUP_COMPLETE');login();shot('fresh-home')
    chord(q,'alt','f');q.key('home')
    for _ in range(9):q.key('down')
    fresh('ZUNO_DESKTOP PAGE id=5',lambda:q.key('ret'));q.key('home');q.key('right');q.key('right');q.key('ret');q.key('right');fresh('ZUNO_DESKTOP CONTROL_REQUEST page=5',lambda:q.key('ret'))
   if mode in ['wrong-keys','damaged']:wait('M12_UNLOCK_FAILED_NO_DESKTOP',seconds=1200)
   p.wait(timeout=180);assert p.returncode==0
  s=text();assert 'reboot: Power down' in s and all(v not in s for v in credentials.values())
  if mode in ['wrong-keys','damaged']:
   for bad in ['GREETER_FRAME','SESSION_ADMITTED','SKIN_PUBLISH','M12_BOOT_TRIAL slot=A try=1']:assert bad not in s
   assert 'M12_BOOT_TRIAL slot=A try=0' in s
   if mode=='wrong-keys':assert s.count('No key available with this passphrase.')==3
  else:
   for bad in ['HEALTH_FAILED','status=11/SEGV','CLEANUP_FAILED','SESSION_END clean=0','BUG:','A22_AGENT_READY']:assert bad not in s
   assert s.count('SESSION_ADMITTED generation=')==2 and s.count('AUTH_DENIED')>=2 and 'CLEANUP_DELEGATED_SHUTDOWN' in s
   assert 'ZUNO_M5 FILE_READ opened=' not in s
  (E/(arch+'-'+mode+'-runtime.json')).write_text(json.dumps({'result':'verified','arch':arch,'mode':mode,'image':str(image),'command':cmd,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'controller_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},indent=2)+'\n');print('A32_DESKTOP_PASS',arch,mode,flush=True)
 finally:
  if p and p.poll() is None:
   if q:
    try:q.execute('system_powerdown');p.wait(timeout=30)
    except Exception:pass
   if p.poll() is None:p.terminate();p.wait(timeout=15)
  if q:q.close()
