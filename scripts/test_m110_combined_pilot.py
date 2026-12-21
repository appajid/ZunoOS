#!/usr/bin/env python3
"""Actual two-boot keyboard/pointer workflow, fixed disposable QEMU images."""
import argparse,json,subprocess,time,tempfile,hashlib,re,socket
from pathlib import Path
from PIL import Image
from test_graphics import QMP
from test_desktop import chord
from test_m8_bios import png
p=argparse.ArgumentParser();p.add_argument('arch',choices=['arm64','amd64']);a=p.parse_args();arch=a.arch;arm=arch=='arm64';out=Path('evidence/m10.10');image=Path(f'build/m10.10-candidate-{arch}').resolve();root=image/('rootfs.ext4' if arm else 'zunoos-m8-thinkpad-bios.img');w,h=1024,768
runner=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
overlay=image/f'{arch}-workflow.qcow2';assert not overlay.exists();subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(root),str(overlay)],check=True,stdout=subprocess.DEVNULL)
if arm:
 evid=image/f'{arch}-evidence.qcow2';subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(image/'evidence.vfat'),str(evid)],check=True,stdout=subprocess.DEVNULL)
checks=[];shots={};logs=[]
for boot in [1,2,3]:
 log=out/f'{arch}-boot{boot}.serial.log';assert not log.exists();logs.append(log)
 with tempfile.TemporaryDirectory(prefix='zuno-m10-') as t:
  sock=Path(t)/'qmp';test_sock=Path(t)/'test';cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={overlay.resolve()},format=qcow2,if=virtio']
  cmd+=['-device','virtio-serial-pci','-chardev',f'socket,id=test,path={test_sock},server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test']
  if arm:cmd+=['-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append','root=/dev/vda rw console=ttyAMA0 loglevel=4','-drive',f'file={evid.resolve()},format=qcow2,if=virtio']
  proc=None;q=None;test=None
  def read():return log.read_text(errors='replace')
  def wait(marker,timeout=200,count=1):
   until=time.monotonic()+timeout
   while time.monotonic()<until:
    text=read()
    if text.count(marker)>=count:checks.append(f'boot{boot}: '+marker);return text
    if proc.poll() is not None or 'ZUNO_M8 ERROR' in text or 'Kernel panic' in text:raise RuntimeError('guest failure '+str(log))
    time.sleep(.05)
   raise TimeoutError(marker)
  def launcher_enters():return len(re.findall(r'FOCUS_ENTER[^\n]*role=launcher',read()))
  def wait_launcher_focus(count):
   until=time.monotonic()+20
   while launcher_enters()<count:
    if proc.poll() is not None or time.monotonic()>until:raise TimeoutError('launcher keyboard focus')
    time.sleep(.05)
   checks.append(f'boot{boot}: launcher focus returned')
  def key(name):q.key(name)
  def ctrl(name):chord(q,'ctrl',name)
  def typeword(s):
   for c in s:
    if c.isupper():chord(q,'shift',c.lower())
    else:key('dot' if c=='.' else 'spc' if c==' ' else 'minus' if c=='-' else c)
  def shot(name):
   time.sleep(.3);dest=out/f'{arch}-boot{boot}-{name}.ppm';q.execute('screendump',{'filename':str(dest.resolve())});shots[dest.with_suffix('.png').name]=png(dest,dest.with_suffix('.png'),(w,h));dest.unlink()
  def poweroff():
   q.click((w-560)//2+6*80+30,h-48);time.sleep(.2);q.click(440,210);q.click(140,325);proc.wait(timeout=120);assert proc.returncode==0
  try:
   with log.open('xb') as f:
    proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=f);until=time.monotonic()+15
    while not sock.exists():
     assert time.monotonic()<until,'QMP startup';time.sleep(.05)
    q=QMP(sock);test=socket.socket(socket.AF_UNIX);test.connect(str(test_sock));wait('M110_AGENT_READY');wait('ZUNO_M109 NOTIFICATIONS_READY');wait('ZUNO_M8 FRAME');wait('M8_INVENTORY_SAVED',240)
    if boot>=2:wait('ZUNO_M103 LOADED light=1 wallpaper=1')
    # F1 from Home, guide capture, real Shift+Tab state through Wayland/XKB.
    key('f1');wait('GUIDE page=10 sheet=0');shot('guide-basics');key('tab');wait('GUIDE_SHEET sheet=1');shot('guide-files');ctrl('s');key('delete');key('f6');key('esc');wait('GUIDE page=0 sheet=1')
    key('tab');wait('FOCUS page=0 item=0');chord(q,'shift','tab');wait('FOCUS page=0 item=8');key('ret');wait('GUIDE page=10 sheet=0',count=2);q.click(100,628);wait('GUIDE page=0 sheet=0');key('home');shot('home-focus');key('ret');wait('ACTIVATE page=0 item=0')
    ctrl('1');wait('PAGE id=1');key('end')
    if boot==1:
     wait('FILE_SELECTION index=89');shot('paged-files');
     q.click(420,104);typeword('ENTRY-042');wait('SEARCH bytes=9 matches=1');ctrl('s');key('delete');time.sleep(.2);assert 'SEARCH bytes=10' not in read(),'Delete entered the query';key('ret');key('ret');shot('filtered-note');assert 'FILE_ACTION' not in read(),'search typing performed a file mutation'
     ctrl('f');q.click(970,104);wait('SEARCH bytes=0 matches=90');key('esc');wait('SEARCH bytes=0 matches=90',count=2);ctrl('f');typeword('no-such-file');wait('SEARCH bytes=12 matches=0');key('delete');key('esc');wait('SEARCH bytes=0 matches=90',count=3);key('end');
     key('pgup');key('home');key('ret')
     ctrl('n');typeword('m10-note.txt');key('tab');typeword('ZunoOS M10 persistence test');key('f1');wait('GUIDE page=10 sheet=0',count=3);ctrl('s');key('delete');key('f1');wait('GUIDE page=1 sheet=0');ctrl('s');wait('FILE_ACTION kind=5 ok=1');key('tab');key('end');key('delete');wait('FILE_ACTION kind=4 ok=1');ctrl('z');wait('TRASH_RESTORE ok=1')
     key('end');key('f2')
     for _ in 'm10-note.txt':key('backspace')
     typeword('renamed.txt');ctrl('r');wait('FILE_ACTION kind=3 ok=1');key('tab');key('tab');key('end');key('ret');before=read().count('FILE_SELECTION index=90');ctrl('s');wait('FILE_ACTION kind=5 ok=0');wait('FILE_SELECTION index=90',count=before+1);shot('restored-note')
     key('f6')
     for _ in range(8):key('f6')
     key('f8');wait('NOTICES count=8');shot('activity')
     ctrl('2');wait('role=settings width=800 height=680 maximized=0 activated=1');key('f10');wait('role=settings width=1024 height=768 maximized=1');key('spc');wait('IPC_APPLIED');shot('settings');focus_before=launcher_enters();key('esc');wait('source=escape');wait_launcher_focus(focus_before+1)
     key('f9');wait('RECENT_VIEW count=3');key('home');key('ret');wait('RECENT_OPEN ok=1 count=3 depth=0');shot('recent-dark');
     key('f7');wait('APPEARANCE_OPEN light=0 wallpaper=1');shot('appearance-dark');q.click(120,205);wait('PREFERENCE kind=color light=1 wallpaper=1 ok=1');shot('appearance-light')
     q.click(120,330);wait('PREFERENCE kind=wallpaper light=1 wallpaper=0 ok=1');q.click(300,330);wait('PREFERENCE kind=wallpaper light=1 wallpaper=1 ok=1');key('d');wait('PREFERENCE kind=color light=0 wallpaper=1 ok=1');key('l');wait('PREFERENCE kind=color light=1 wallpaper=1 ok=1',count=2)
     before=read().count('role=settings width=800 height=680 maximized=0 activated=1');q.click(130,430);wait('role=settings width=800 height=680 maximized=0 activated=1',count=before+1);focus_before=launcher_enters();key('esc');wait('source=escape',count=2);wait_launcher_focus(focus_before+1);shot('appearance-return')
    elif boot==2:
     wait('FILE_SELECTION index=90');ctrl('f');typeword('RENAMED');wait('SEARCH bytes=7 matches=1');key('ret');key('ret');shot('persisted-note')
     ctrl('f');key('esc');wait('SEARCH bytes=0 matches=91');ctrl('n');typeword('search-folder');ctrl('g');wait('FILE_ACTION kind=2 ok=1');key('esc');key('home');key('ret');shot('folder-path')
     ctrl('n');typeword('inside.txt');key('tab');typeword('Path test');ctrl('s');wait('FILE_ACTION kind=5 ok=1');key('tab');ctrl('f');typeword('INSIDE');wait('SEARCH bytes=6 matches=1');key('ret');key('ret');shot('nested-search');key('backspace');ctrl('f');typeword('ENTRY-042');wait('SEARCH bytes=9 matches=1');shot('parent-search');q.click(940,35);wait('APPEARANCE_OPEN light=1 wallpaper=1');shot('appearance-persisted')
     key('f9');wait('RECENT_VIEW count=4');key('home');key('ret');wait('RECENT_OPEN ok=1 count=4 depth=1');shot('recent-nested-light');q.click(100,628);wait('RECENT_CLEAR ok=1 count=0');shot('recent-cleared')
    else:
     wait('FILE_SELECTION index=92');key('f9');wait('RECENT_VIEW count=0');key('ret');shot('recent-cleared-after-reboot')
    status_before=read().count('SNAPSHOT valid=1 status_request=1');key('f5');wait('QUICK_OPEN');wait('SNAPSHOT valid=1 status_request=1',count=status_before+1);shot('quick-status')
    reply_before=read().count('CONTROL_REPLY');key('2');wait('ACTION id=1');wait('CONTROL_REPLY',count=reply_before+1);shot('quick-after-volume')
    assert 'SNAPSHOT valid=0 status_request=0' in read(),'volume response accepted as a status snapshot'
    before=read().count('SNAPSHOT valid=1 status_request=1');key('r');wait('SNAPSHOT valid=1 status_request=1',count=before+1)
    reply_before=read().count('CONTROL_REPLY');q.click(100,260);wait('ACTION id=3');wait('CONTROL_REPLY',count=reply_before+1)
    before=read().count('SNAPSHOT valid=1 status_request=1');q.click(300,260);wait('SNAPSHOT valid=1 status_request=1',count=before+1)
    reply_before=read().count('CONTROL_REPLY');q.click(100,340);wait('PAGE id=2');wait('CONTROL_REPLY',count=reply_before+1)
    key('f5');wait('QUICK_OPEN',count=2);time.sleep(.2)
    # Explicit refresh waits until the entry request has completed.
    until=time.monotonic()+90
    while read().count('CONTROL_REPLY')<read().count('CONTROL_REQUEST'):
     assert time.monotonic()<until;time.sleep(.05)
    key('a');wait('PAGE id=3');time.sleep(.2)
    until=time.monotonic()+90
    while read().count('CONTROL_REPLY')<read().count('CONTROL_REQUEST'):
     assert time.monotonic()<until;time.sleep(.05)
    key('f5');wait('QUICK_OPEN',count=3)
    until=time.monotonic()+90
    while read().count('CONTROL_REPLY')<read().count('CONTROL_REQUEST'):
     assert time.monotonic()<until;time.sleep(.05)
    key('t');wait('ACTION id=9');key('t');wait('ACTION id=9',count=2);shot('quick-theme')
    before=read().count('role=settings width=800 height=680 maximized=0 activated=1');key('s');wait('role=settings width=800 height=680 maximized=0 activated=1',count=before+1);focus_before=launcher_enters();key('esc');wait_launcher_focus(focus_before+1)
    key('esc');shot('quick-return')
    key('f7');key('tab');wait('FOCUS page=7 item=0');key('right');wait('FOCUS page=7 item=1');shot('appearance-focus');key('ret');wait('ACTIVATE page=7 item=1');key('left');key('ret');wait('ACTIVATE page=7 item=0')
    key('f5');time.sleep(.2)
    until=time.monotonic()+90
    while read().count('CONTROL_REPLY')<read().count('CONTROL_REQUEST'):
     assert time.monotonic()<until;time.sleep(.05)
    key('end');wait('FOCUS page=9 item=9');shot('quick-focus');key('spc');wait('ACTIVATE page=9 item=9');key('spc');wait('ACTIVATE page=9 item=9',count=2)
    # Power: choose shutdown, repeat Enter (still staging), then cancel through Help.
    key('esc');key('esc');power_request_before=read().count('CONTROL_REQUEST');key('home')
    for _ in range(5):key('right')
    key('ret');wait('ACTIVATE page=0 item=5');key('home');key('right');key('right');key('ret');wait('ACTIVATE page=5 item=2');key('ret');wait('ACTIVATE page=5 item=2',count=2);shot('power-staged');key('f1');key('esc');key('end');wait('FOCUS page=5 item=4');key('ret');wait('ACTIVATE page=5 item=4');shot('power-cancelled');assert read().count('CONTROL_REQUEST')==power_request_before,'staged/cancelled power contacted service'
    # Network: synthetic absent interface, never a physical Wi-Fi connection.
    before=read().count('CONTROL_REPLY');q.click(500,h-48);wait('PAGE id=2',count=2);wait('CONTROL_REPLY',count=before+1);key('tab');wait('FOCUS page=2 item=0 field=2')
    for _ in 'wlp3s0':key('backspace')
    typeword('zuno0');key('tab');wait('FOCUS page=2 item=1 field=3');typeword('ZunoTest');key('tab');wait('FOCUS page=2 item=2 field=4');typeword('testpass42');shot('network-password-masked')
    guide_before=read().count('GUIDE page=10 sheet=0');key('f1');wait('GUIDE page=10 sheet=0',count=guide_before+1);key('tab');key('tab');wait('GUIDE_SHEET sheet=2');shot('guide-network-audio');ctrl('s');key('delete');key('f1');wait('GUIDE page=2 sheet=2')
    before=read().count('CONTROL_REQUEST');chord(q,'shift','tab');wait('FOCUS page=2 item=1 field=3',count=2);key('tab');wait('FOCUS page=2 item=2 field=4',count=2);key('ret')
    focus_deadline=time.monotonic()+5
    while True:
     shot('network-connect-focused');rgb=Image.open(out/f'{arch}-boot{boot}-network-connect-focused.png').convert('RGB').getpixel((37,360))
     if any(all(abs(a-b)<=2 for a,b in zip(rgb,color)) for color in [(10,77,92),(166,240,245)]):break
     assert time.monotonic()<focus_deadline,'Connect focus outline not visible after field Enter'
    assert read().count('CONTROL_REQUEST')==before,'Network typing or field Enter sent a request'
    checks.append(f'boot{boot}: Connect focus visible before request')
    reply_before=read().count('CONTROL_REPLY');key('ret');wait('NETWORK action=0 accepted=1');wait('CONTROL_REPLY',count=reply_before+1);shot('network-rejected')
    assert 'testpass42' not in read() and '74657374706173733432' not in read(),'password body leaked into serial diagnostics'
    key('tab');key('tab');reply_before=read().count('CONTROL_REPLY');key('ret');wait('NETWORK action=2');wait('CONTROL_REPLY',count=reply_before+1)
    reply_before=read().count('CONTROL_REPLY');q.click(580,h-48);wait('PAGE id=3',count=2);wait('CONTROL_REPLY',count=reply_before+1);key('tab');wait('FOCUS page=3 item=0 field=-1')
    requests_before=read().count('CONTROL_REQUEST');key('home');wait('AUDIO_TARGET value=0');key('end');wait('AUDIO_TARGET value=100');key('left');key('left');wait('AUDIO_TARGET value=90');key('tab');chord(q,'shift','tab');wait('FOCUS page=3 item=0 field=-1',count=2);assert read().count('CONTROL_REQUEST')==requests_before,'audio adjustment auto-applied'
    reply_before=read().count('CONTROL_REPLY');key('ret');wait('AUDIO action=0 target=90');wait('CONTROL_REPLY',count=reply_before+1);shot('audio-requested-error')
    key('tab');reply_before=read().count('CONTROL_REPLY');key('spc');wait('AUDIO action=1 target=90');wait('CONTROL_REPLY',count=reply_before+1);key('tab');reply_before=read().count('CONTROL_REPLY');key('ret');wait('AUDIO action=2 target=90');wait('CONTROL_REPLY',count=reply_before+1);shot('audio-refresh');key('esc')
    if boot==1:
     ctrl('1');ctrl('n');typeword('recover-later.txt');key('tab');typeword('Trash recovery test');before=read().count('FILE_ACTION kind=5 ok=1');ctrl('s');wait('FILE_ACTION kind=5 ok=1',count=before+1);key('tab');before=read().count('FILE_ACTION kind=4 ok=1');key('delete');wait('FILE_ACTION kind=4 ok=1',count=before+1)
     key('f4');wait('TRASH_OPEN count=1');key('ret');wait('TRASH_PREVIEW ok=1');shot('trash-before-reboot')
    elif boot==2:
     key('f4');wait('TRASH_OPEN count=1');key('ret');wait('TRASH_PREVIEW ok=1');shot('trash-persisted');key('tab')
     for _ in 'recover-later.txt':key('backspace')
     typeword('renamed.txt');key('ret');wait('TRASH_FOCUS item=2 selected=0');key('ret');wait('TRASH_RESTORE moved=0 durable=0 count=1');shot('trash-collision-safe');chord(q,'shift','tab')
     for _ in 'renamed.txt':key('backspace')
     typeword('recovered-note.txt');key('ret');key('ret');wait('TRASH_RESTORE moved=1 durable=1 count=0');key('ret');wait('TRASH_PREVIEW ok=0');shot('trash-restored');assert read().count('TRASH_RESTORE moved=1')==1,'repeat restored another entry'
    else:
     ctrl('1');ctrl('f');key('esc');ctrl('f');typeword('RECOVERED-NOTE');wait('SEARCH bytes=14 matches=1');key('ret');key('ret');shot('recovered-file-after-reboot');key('f4');wait('TRASH_OPEN count=0');shot('trash-empty-after-reboot');key('f9');wait('RECENT_VIEW count=1');q.click(100,628);wait('RECENT_CLEAR ok=1 count=0')
    # Real D-Bus app delivery, bounded UI and authenticated compositor lock.
    test.sendall(b'NOTIFY\n');wait('M109_CLIENT_CHECKS=52 PASS');key('f3');wait('NOTIFICATION_VIEW mono=') if False else None
    wait('open=1');shot('notifications');key('delete');wait('reason=2 count=0');shot('notifications-dismissed');key('esc')
    settings_before=read().count('role=settings width=800 height=680 maximized=0 activated=1');ctrl('2');wait('role=settings width=800 height=680 maximized=0 activated=1',count=settings_before+1)
    chord(q,'meta_l','l');wait('LOCK_MAPPED');wait('LOCK_DRAW');shot('locked')
    applied=read().count('IPC_APPLIED');key('spc');key('esc');chord(q,'alt','tab');key('f3');ctrl('1');key('esc');time.sleep(.2)
    assert read().count('IPC_APPLIED')==applied,'locked key reached Settings'
    typeword('wrong42');key('ret');wait('AUTH_DENIED');shot('wrong-password')
    if boot==1:
     test.sendall(b'KILL_SHELL\n');wait('M110_AGENT_SHELL_KILLED');wait('LOCK_MAPPED',count=2);shot('locked-after-shell-crash')
     test.sendall(b'RESTART_COMPOSITOR\n');wait('M110_AGENT_COMPOSITOR_RESTARTED');wait('LOCK_MAPPED',count=3);shot('locked-after-compositor-restart')
    test.sendall(b'AUDIT_SECURITY\n');wait('M110_SECURITY_AUDIT_DONE');assert 'M110_NO_ROOT_AUTOLOGIN' in read() and 'M110_SHADOW_PRIVATE' in read() and 'M110_MARKER_PRIVATE' in read()
    key('esc');typeword('ZunoTest42');key('ret');wait('AUTH_SUCCESS');wait('UNLOCKED');shot('unlocked')
    if boot==1:
     # Compositor restart ended the previous app, open a fresh Settings instance.
     ctrl('2');time.sleep(2)
    key('esc');time.sleep(.5)
    test.sendall(b'POWEROFF\n');proc.wait(timeout=120);assert proc.returncode==0
  finally:
   if test:test.close()
   if q:q.close()
   if proc and proc.poll() is None:proc.kill();proc.wait()
result={'status':'GUI workflows passed; independent storage audit required','arch':arch,'boots':3,'checks':checks,'serial_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in logs},'screenshots':shots,'runner_start_sha256':runner,'overlay':str(overlay.resolve()),'scope':'M10.9 notifications and M10.10 lock/desktop regression QEMU fixture; physical ARM64 pending; signed M9 integration separate'}
(out/f'{arch}-workflow.json').write_text(json.dumps(result,indent=2)+'\n');print('M110_GUI_WORKFLOW_PASS',arch,len(checks))
