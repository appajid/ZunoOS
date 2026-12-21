from pathlib import Path
import os,sys,subprocess,tempfile,time,json,hashlib
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
arch=sys.argv[1];arm=arch=='arm64';E=Path('evidence/m15.1-input-menu-v1/qemu-r6c2');D=Path(f'build/m151-compact-v{4 if arm else 3}-{arch}').resolve();image=D/'desktop-test.img'
for boot in ([4] if arm else [1,2]):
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
  def choose(id,mouse=False):
   fresh('ZUNO_INPUT_MENU open=1',lambda:click(925,16));before=text().count('INPUT_KEYMAP')
   if mouse:action=lambda:click(800,57+id*30)
   else:
    q.key('home')
    for _ in range(id):q.key('down')
    action=lambda:q.key('ret')
   fresh(f'ZUNO_INPUT_SELECTED id={id} saved=1',action);wait('INPUT_KEYMAP',before=before);time.sleep(.3)
  try:
   with log.open('xb') as out:
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out);deadline=time.monotonic()+60
    while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
    q=QMP(t/'qmp');wait('Enter passphrase for ',1200)
    for c in 'M12UserUnlockPassword\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.05)
    wait('ZUNO_M9 HEALTHY slot=A');wait('role=launcher width=1024 height=768');wait(f'ZUNO_INPUT_READY selected={0 if boot in [1,4] else 5} layouts=6');wait(f'ZUNO_INPUT_REPLY ok=1 selected={0 if boot in [1,4] else 5} durable=1');shot('home')
    if boot==1:
     fresh('ZUNO_INPUT_MENU open=1 page=0 field=-1',lambda:click(925,16));shot('quick-menu-dark');q.key('esc');fresh('ZUNO_M103 PREFERENCE kind=color light=1',lambda:click(996,16));fresh('ZUNO_INPUT_MENU open=1',lambda:click(925,16));shot('quick-menu-light');q.key('esc')
     click(408,740);chord(q,'ctrl','n');type_text('compact-note.txt');q.key('tab');type_text('hello ')
     fresh('ZUNO_INPUT_MENU open=1 page=1 field=1',lambda:click(925,16));q.key('esc');type_text('draft ')
     choose(2)
     for key in ['k','d','k']:q.key(key)
     choose(1,mouse=True)
     for key in ['k','d','k']:q.key(key)
     fresh('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'));shot('draft-focus-preserved')
     choose(0);chord(q,'ctrl','n');type_text('settings-note.txt');q.key('tab');type_text('settings ')
     fresh('ZUNO_INPUT_MENU open=1 page=1 field=1',lambda:click(925,16));q.key('end');fresh('ZUNO_M8 SHELL_REQUEST',lambda:q.key('ret'));wait('role=settings width=800 height=680');wait('ZUNO_INPUT_SETTINGS_OPEN source=menu');shot('keyboard-settings-window')
     fresh('role=settings width=1024 height=768 maximized=1',lambda:q.key('f10'));fresh('ZUNO_INPUT_SELECTED id=3 saved=1',lambda:click(200,411));shot('settings-selected-tamil')
     q.key('home')
     for _ in range(5):q.key('down')
     fresh('ZUNO_INPUT_SELECTED id=5 saved=1',lambda:q.key('ret'));fresh('role=settings width=800 height=680 maximized=0',lambda:q.key('f10'));shot('compact-settings-selected')
     q.key('esc');fresh('ZUNO_INPUT_SETTINGS_OPEN source=ui',lambda:q.key('k'));q.key('esc');before_focus=text().count('FOCUS_ENTER');fresh('LOGOUT',lambda:q.key('esc'));wait('FOCUS_ENTER',before=before_focus);time.sleep(.3)
     q.key('k');fresh('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'));shot('settings-effect-and-editor-focus')
    else:
     assert 'ZUNO_INPUT_SELECTED' not in text(),'layout changed before cold check';fresh('ZUNO_INPUT_MENU open=1',lambda:click(925,16));shot('quick-menu-persisted');q.key('esc');choose(0);click(408,740)
     for name,size in [('compact-note.txt',30),('settings-note.txt',12)]:
      chord(q,'ctrl','f');q.key('esc');chord(q,'ctrl','f');type_text(name);wait('matches=1');q.key('ret');fresh('ZUNO_M110 DOCUMENT_OPEN bytes='+str(size),lambda:q.key('ret'));shot('reopened-'+name)
     fresh('role=settings width=800 height=680',lambda:click(460,740));wait('IPC_READY');assert 'ZUNO_INPUT_SETTINGS_OPEN source=menu' not in text();shot('general-settings');fresh('IPC_APPLIED',lambda:q.key('spc'));fresh('M5_PICKER_REQUEST',lambda:q.key('o'));wait('role=picker');time.sleep(1);picker_focus=text().count('FOCUS_ENTER');fresh('ZUNO_M5 FILE_READ opened=',lambda:q.key('ret'));wait('FOCUS_ENTER',before=picker_focus);time.sleep(.3)
     fresh('ZUNO_INPUT_SETTINGS_OPEN source=ui',lambda:q.key('k'));q.key('home')
     for _ in range(5):q.key('down')
     fresh('ZUNO_INPUT_SELECTED id=5 saved=1',lambda:q.key('ret'));q.key('esc');before_focus=text().count('FOCUS_ENTER');fresh('LOGOUT',lambda:q.key('esc'));wait('FOCUS_ENTER',before=before_focus);time.sleep(.3)
    fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'));shot('lock');type_text('wrong123');fresh('AUTH_DENIED',lambda:q.key('ret'));q.key('esc');type_text('M12LoginPassword42');fresh('AUTH_SUCCESS',lambda:q.key('ret'));shot('unlocked')
    fresh('ZUNO_DESKTOP PAGE id=5',lambda:click(668,740));click(450,210);click(100,320);p.wait(timeout=120);assert p.returncode==0
   s=text();assert 'M12_AGENT_READY' not in s and 'M147_DIAGNOSTIC_TOOLS' not in s and 'BUG: finalizing a layer' not in s
   (E/f'{arch}-boot{boot}.json').write_text(json.dumps({'result':'verified','scope':'compact input menu and actual System Settings, no QA observer/share','command':cmd,'cold_persistence':boot==2,'quick_menu_preserved_editor_focus':boot==1,'System_Settings_keyboard_direct_open':boot==1,'Settings_app_mouse_keyboard_selection':True,'normal_General_motion_and_portal_retained':boot==2,'lock_wrong_denied_correct_unlock':True,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest()},indent=2)+'\n');print('COMPACT_INPUT_QEMU_PASS',arch,boot,flush=True)

  finally:
   if p and p.poll() is None:
    if q:
     q.execute('system_powerdown')
     try:p.wait(timeout=30)
     except subprocess.TimeoutExpired:q.execute('quit');p.wait(timeout=10)
   if q:q.close()
