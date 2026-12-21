from pathlib import Path
import subprocess,tempfile,time,socket,json,hashlib,sys
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
E=Path('evidence/a2.2-session-diag-r1');a=sys.argv[1];mode=sys.argv[2];assert a in ['arm64','amd64'];assert mode in ['normal','cold','diagnostic'];arm=a=='arm64';D=Path(f'build/a22-r4-{a}').resolve();tag=a+'-'+mode;log=E/(tag+'.serial.log');assert not log.exists()
image=D/('diagnostic.img' if mode=='diagnostic' else 'normal-r2.img')
with tempfile.TemporaryDirectory(prefix='zuno-a22-') as td:
 t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 if mode=='diagnostic':cmd+=['-fsdev',f'local,id=tools,path={D}/tools,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=tools,mount_tag=m147tools','-fsdev',f'local,id=bundles,path={D}/bundles,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=bundles,mount_tag=m9bundles']
 if arm:
  v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
 p=q=port=None
 def text():return log.read_text(errors='replace')
 def wait(marker,seconds=150,count=1):
  end=time.monotonic()+seconds
  while text().count(marker)<count:assert p.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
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
 def login():
  painted=text().count('ZUNO_M8 SKIN_PUBLISH');typing('M12LoginPassword42');fresh('LOGIN_ACTIVE',lambda:q.key('ret'));wait('ZUNO_M8 SKIN_PUBLISH',count=painted+1);time.sleep(.5)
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
   for c in 'M12UserUnlockPassword\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.05)
   wait('GREETER_FRAME');wait('ZUNO_M9 HEALTHY slot=A');wait('A22_AGENT_READY');login();shot('first-home');agent('DUMP','A22_DUMP_END')
   signout();shot('logout');login();shot('second-home');agent('DUMP','A22_DUMP_END');time.sleep(3);agent('DUMP','A22_DUMP_END');shot('second-home-after-idle')
   click(668,740);time.sleep(3);agent('DUMP','A22_DUMP_END');shot('after-power-dock');port.sendall(b'SHUTDOWN\n');p.wait(timeout=120)
  (E/'inspection.json').write_text(json.dumps({'command':cmd,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'scope':'diagnostic investigation only'},indent=2)+'\n');print('A22_SESSION_INSPECTION_COLLECTED',flush=True)
 finally:
  if p and p.poll() is None and q:
   if port:
    try:port.sendall(b'SHUTDOWN\n');p.wait(timeout=60)
    except Exception:pass
   if p.poll() is None:
    q.execute('system_powerdown')
    try:p.wait(timeout=30)
    except subprocess.TimeoutExpired:q.execute('quit');p.wait(timeout=10)
  if port:port.close()
  if q:q.close()
