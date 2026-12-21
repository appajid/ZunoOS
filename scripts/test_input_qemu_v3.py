from pathlib import Path
import os,sys,subprocess,tempfile,time,json,hashlib
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
arch=sys.argv[1];arm=arch=='arm64';E=Path('evidence/m15.1-input-v1');D=Path(f'build/m151-input-v3-{arch}').resolve();image=D/'desktop-test.img'
for boot in [1,2]:
 log=E/f'{arch}-boot{boot}.serial.log';assert not log.exists()
 with tempfile.TemporaryDirectory(prefix='zuno-input-qemu-') as temp:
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
    else:q.key({' ':'spc','.':'dot','-':'minus'}.get(c,c))
  def choose(id):
   click(925,16);time.sleep(.4);before=text().count('INPUT_KEYMAP');fresh(f'ZUNO_INPUT_SELECTED id={id} saved=1',lambda:click(150,190+id*64));wait('INPUT_KEYMAP',before=before);wait(f'ZUNO_INPUT_REPLY ok=1 selected={id} durable=1');time.sleep(.25)
  try:
   with log.open('xb') as out:
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out);deadline=time.monotonic()+60
    while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
    q=QMP(t/'qmp');wait('Enter passphrase for ',1200)
    for c in 'M12UserUnlockPassword\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.05)
    wait('ZUNO_M9 HEALTHY slot=A');wait('role=launcher width=1024 height=768');wait(f'ZUNO_INPUT_READY selected={0 if boot==1 else 5} layouts=6');wait(f'ZUNO_INPUT_REPLY ok=1 selected={0 if boot==1 else 5} durable=1');shot('home')
    if boot==1:
     fresh('ZUNO_DESKTOP PAGE id=2',lambda:click(850,16));shot('network');click(888,16);shot('bluetooth-unconfigured');q.key('esc');click(925,16);shot('languages-dark');click(996,16);shot('languages-light')
     for i in range(6):
      choose(0);click(408,740);chord(q,'ctrl','n');type_text(f'input-{i}.txt');q.key('tab');choose(i);click(408,740);click(300,235)
      for key in ['k','d','k']:q.key(key)
      fresh('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'));shot(f'typed-{i}')
     # Prepare an ASCII filename, select Malayalam, then keep it across unlock.
     choose(0);click(408,740);chord(q,'ctrl','n');type_text('post-lock.txt');q.key('tab');choose(5);click(408,740);click(300,235)
    else:
     assert 'ZUNO_INPUT_SELECTED' not in text(),'layout changed before cold persistence check'
     click(925,16);shot('languages-persisted');choose(0);click(408,740)
     for i in range(6):
      chord(q,'ctrl','f');q.key('esc');chord(q,'ctrl','f');type_text(f'input-{i}.txt');wait('matches=1');q.key('ret');fresh('ZUNO_M110 DOCUMENT_OPEN bytes='+('3' if i==0 else '9'),lambda:q.key('ret'));shot(f'reopened-{i}')
     choose(5);click(356,740)
    fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'));shot('lock-english-password');type_text('wrong123');fresh('AUTH_DENIED',lambda:q.key('ret'));q.key('esc');type_text('M12LoginPassword42');fresh('AUTH_SUCCESS',lambda:q.key('ret'));shot('unlocked')
    if boot==1:
     q.key('k');fresh('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'));shot('post-lock-malayalam')
    fresh('ZUNO_DESKTOP PAGE id=5',lambda:click(668,740));click(450,210);click(100,320);p.wait(timeout=120);assert p.returncode==0
   s=text();assert 'M12_AGENT_READY' not in s and 'M147_DIAGNOSTIC_TOOLS' not in s and 'BUG: finalizing a layer' not in s
   (E/f'{arch}-boot{boot}.json').write_text(json.dumps({'result':'verified','scope':'input/status feature only; ordinary root/initrd, no QA observer/share','command':cmd,'cold_layout_persistence':boot==2,'six_layouts_typed_saved':boot==1,'six_files_reopened':boot==2,'lock_US_password_wrong_denied_correct_unlock':True,'selected_layout_restored_without_switching':boot==1,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest()},indent=2)+'\n');print('INPUT_QEMU_PASS',arch,boot,flush=True)
  finally:
   if p and p.poll() is None:
    if q:
     q.execute('system_powerdown')
     try:p.wait(timeout=30)
     except subprocess.TimeoutExpired:q.execute('quit');p.wait(timeout=10)
   if q:q.close()
