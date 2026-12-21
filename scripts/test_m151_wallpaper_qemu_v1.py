"""Real Wayland input and two cold boots; no QA agents or shared test payload."""
from pathlib import Path
import os,sys,subprocess,tempfile,time,json,hashlib
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
arch=sys.argv[1];arm=arch=='arm64';E=Path('evidence/m15.1-wallpaper-library-v1');D=Path(f'build/m151-wallpaper-library-v1-{arch}').resolve();image=D/'desktop-test.img'
assert (E/f'{arch}-assembly.json').exists()
for boot in [1,2]:
 log=E/f'{arch}-boot{boot}.serial.log';assert not log.exists()
 with tempfile.TemporaryDirectory(prefix='zuno-wallpapers-qemu-') as temp:
  t=Path(temp);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
  if arm:
   var=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(var)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={var}']
  p=q=None
  def text():return log.read_text(errors='replace')
  def wait(marker,seconds=180,before=0):
   deadline=time.monotonic()+seconds
   while text().count(marker)<=before:assert p.poll() is None and time.monotonic()<deadline,marker;time.sleep(.1)
  def fresh(marker,action):
   before=text().count(marker);action();wait(marker,before=before)
  def click(x,y):
   q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]});time.sleep(.15);q.click(x,y)
  def shot(name):
   time.sleep(1);f=E/f'{arch}-boot{boot}-{name}.ppm';q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
  def type_text(value):
   for c in value:
    if c.isupper():chord(q,'shift',c.lower())
    else:q.key(c)
  try:
   with log.open('xb') as out:
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out);deadline=time.monotonic()+60
    while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
    q=QMP(t/'qmp');wait('Enter passphrase for ',1200)
    for c in 'M12UserUnlockPassword\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.05)
    wait('ZUNO_M9 HEALTHY slot=A');wait('role=launcher width=1024 height=768');wait('ZUNO_M151_WALLPAPER id='+('0' if boot==1 else '9')+' ok=1');shot('home-initial')
    if boot==1:
     click(160,16);click(200,308);shot('gallery')
     for i in range(10):fresh(f'ZUNO_M151_WALLPAPER_SAVE id={i} ok=1',lambda i=i:click(45+(i%5)*184,180+(i//5)*156))
     q.key('home');fresh('ZUNO_M151_WALLPAPER_SAVE id=0 ok=1',lambda:q.key('ret'))
     q.key('end');fresh('ZUNO_M151_WALLPAPER_SAVE id=9 ok=1',lambda:q.key('ret'));shot('gallery-selected')
     fresh('ZUNO_DESKTOP PAGE id=0',lambda:click(356,740));shot('taj-home-dark')
     fresh('ZUNO_M103 PREFERENCE kind=color light=1',lambda:click(996,16));shot('taj-home-light')
    else:
     assert 'ZUNO_M151_WALLPAPER_SAVE' not in text(),'cold selection modified before check'
     q.key('f6');shot('gallery-persisted');click(356,740)
    fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'));shot('taj-lock');type_text('M12LoginPassword42');fresh('AUTH_SUCCESS',lambda:q.key('ret'));shot('unlocked')
    fresh('ZUNO_DESKTOP PAGE id=5',lambda:click(668,740));click(450,210);click(100,320);p.wait(timeout=120);assert p.returncode==0
   s=text();assert 'M12_AGENT_READY' not in s and 'M147_DIAGNOSTIC_TOOLS' not in s and 'BUG: finalizing a layer' not in s
   (E/f'{arch}-boot{boot}.json').write_text(json.dumps({'result':'verified','scope':'wallpaper feature only, ordinary root/initrd; no QA observer or share','command':cmd,'cold_persistence':boot==2,'all_ten_mouse_selection':boot==1,'keyboard_first_last':boot==1,'lock_unlock':True,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest()},indent=2)+'\n');print('WALLPAPER_QEMU_PASS',arch,boot,flush=True)
  finally:
   if p and p.poll() is None:
    if q:
     q.execute('system_powerdown')
     try:p.wait(timeout=30)
     except subprocess.TimeoutExpired:q.execute('quit');p.wait(timeout=10)
   if q:q.close()
