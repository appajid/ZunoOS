#!/usr/bin/env python3
"""Actual two-boot keyboard/pointer workflow, fixed disposable QEMU images."""
import argparse,json,subprocess,time,tempfile,hashlib,re,socket
from pathlib import Path
from PIL import Image
from test_graphics import QMP
from test_desktop import chord
from test_m8_bios import png
p=argparse.ArgumentParser();p.add_argument('arch',choices=['arm64','amd64']);a=p.parse_args();arch=a.arch;arm=arch=='arm64';out=Path('evidence/m10-closure');image=Path(f'build/m10.10-closure-{arch}').resolve();root=image/('rootfs.ext4' if arm else 'zunoos-m8-thinkpad-bios.img');w,h=1024,768
runner=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
overlay=image/f'{arch}-security.qcow2';assert not overlay.exists();subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(root),str(overlay)],check=True,stdout=subprocess.DEVNULL)
if arm:
 evid=image/f'{arch}-security-evidence.qcow2';subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(image/'evidence.vfat'),str(evid)],check=True,stdout=subprocess.DEVNULL)
checks=[];shots={};logs=[]
for boot in [1,2]:
 log=out/f'{arch}-security-final-boot{boot}.serial.log';assert not log.exists();logs.append(log)
 with tempfile.TemporaryDirectory(prefix='zuno-m10-') as t:
  sock=Path(t)/'qmp';test_sock=Path(t)/'test';cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={overlay.resolve()},format=qcow2,if=virtio']
  cmd+=['-device','virtio-serial-pci','-chardev',f'socket,id=test,path={test_sock},server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test']
  if arm:cmd+=['-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append','root=/dev/vda rw console=ttyAMA0 loglevel=4','-drive',f'file={evid.resolve()},format=qcow2,if=virtio']
  proc=None;q=None;test=None
  def read():return log.read_text(errors='replace')
  def wait(marker,timeout=480,count=1):
   until=time.monotonic()+timeout
   while time.monotonic()<until:
    text=read()
    if text.count(marker)>=count:checks.append(f'boot{boot}: '+marker);return text
    if proc.poll() is not None or 'Kernel panic' in text:raise RuntimeError('guest failure '+str(log))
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
   time.sleep(.3);dest=out/f'{arch}-security-final-boot{boot}-{name}.ppm';q.execute('screendump',{'filename':str(dest.resolve())});shots[dest.with_suffix('.png').name]=png(dest,dest.with_suffix('.png'),(w,h));dest.unlink()
  def poweroff():
   q.click((w-560)//2+6*80+30,h-48);time.sleep(.2);q.click(440,210);q.click(140,325);proc.wait(timeout=120);assert proc.returncode==0
  try:
   with log.open('xb') as f:
    proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=f);until=time.monotonic()+15
    while not sock.exists():
     assert time.monotonic()<until,'QMP startup';time.sleep(.05)
    q=QMP(sock);test=socket.socket(socket.AF_UNIX);test.connect(str(test_sock));wait('M110_AGENT_READY');wait('ZUNO_M109 NOTIFICATIONS_READY');wait('ZUNO_M8 FRAME');wait('M8_INVENTORY_SAVED',240)
    test.sendall(b'A11Y_HOME\n');wait('M110_A11Y_GUI_VERIFIED mode=home');test.sendall(b'A11Y_PRIVACY\n');wait('M110_A11Y_POLICY_VERIFIED checks=2')
    if boot==1:
     ctrl('1');wait('PAGE id=1');ctrl('n');typeword('compose.txt');key('tab');key('alt_r');key('apostrophe');key('e');ctrl('s');wait('FILE_ACTION kind=5 ok=1');shot('composed-note');test.sendall(b'A11Y_FILE\n');wait('M110_A11Y_GUI_VERIFIED mode=file')
    else:
     ctrl('1');ctrl('f');typeword('COMPOSE');wait('SEARCH bytes=7 matches=1');key('ret');key('ret');wait('DOCUMENT_OPEN bytes=2');shot('composed-note-persisted')
    # Real D-Bus app delivery, bounded UI and authenticated compositor lock.
    test.sendall(b'NOTIFY\n');wait('M109_CLIENT_CHECKS=52 PASS');key('f3');None
    wait('open=1');shot('notifications');key('delete');wait('reason=2 count=0');shot('notifications-dismissed');key('esc')
    settings_before=read().count('role=settings width=800 height=680 maximized=0 activated=1');ctrl('2');wait('role=settings width=800 height=680 maximized=0 activated=1',count=settings_before+1)
    test.sendall(b'A11Y_SETTINGS\n');wait('M110_A11Y_GUI_VERIFIED mode=settings');test.sendall(b'A11Y_LOCK_WATCH\n');wait('M110_A11Y_LOCK_WATCH_READY');chord(q,'meta_l','l');wait('LOCK_MAPPED');wait('LOCK_DRAW');shot('locked');wait('M110_A11Y_GUI_VERIFIED mode=lock-watch')
    applied=read().count('IPC_APPLIED');key('spc');key('esc');chord(q,'alt','tab');key('f3');ctrl('1');key('esc');time.sleep(.2)
    assert read().count('IPC_APPLIED')==applied,'locked key reached Settings'
    typeword('wrong');key('alt_r');key('apostrophe');key('e');shot('password-masked');key('ret');wait('AUTH_DENIED');shot('wrong-password')
    if boot==1:
     test.sendall(b'KILL_SHELL\n');wait('M110_AGENT_SHELL_KILLED');wait('LOCK_MAPPED',count=2);shot('locked-after-shell-crash')
     test.sendall(b'RESTART_COMPOSITOR\n');wait('M110_AGENT_COMPOSITOR_RESTARTED');wait('LOCK_MAPPED',count=3);shot('locked-after-compositor-restart')
    test.sendall(b'AUDIT_SECURITY\n');wait('M110_SECURITY_AUDIT_DONE');assert 'M110_NO_ROOT_AUTOLOGIN' in read() and 'M110_SHADOW_PRIVATE' in read() and 'M110_MARKER_PRIVATE' in read() and 'M110_DIAGNOSTIC_MENU_MASKED' in read()
    key('esc');typeword('ZunoTest42');key('ret');wait('AUTH_SUCCESS');wait('UNLOCKED');shot('unlocked')
    if boot==1:
     # Compositor restart ended the previous app, open a fresh Settings instance.
     time.sleep(.5)
    key('esc');time.sleep(.5)
    if boot==1:
     ctrl('1');ctrl('n');typeword('after-lock.txt');key('tab');typeword('Unlocked workflow');ctrl('s');wait('FILE_ACTION kind=5 ok=1',count=2);shot('after-unlock-document')
    test.sendall(b'POWEROFF\n');proc.wait(timeout=120);assert proc.returncode==0
  finally:
   if proc and proc.poll() is None:
    try:
     if test:test.sendall(b'POWEROFF\n');proc.wait(timeout=30)
    except (OSError,subprocess.TimeoutExpired):pass
    if proc.poll() is None:proc.kill();proc.wait()
   if test:test.close()
   if q:q.close()
result={'status':'GUI workflows passed; independent storage audit required','arch':arch,'boots':2,'checks':checks,'serial_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in logs},'screenshots':shots,'runner_start_sha256':runner,'overlay':str(overlay.resolve()),'scope':'M10.9 notifications and M10.10 lock/desktop regression QEMU fixture; physical ARM64 pending; signed M9 integration separate'}
(out/f'{arch}-security-final.json').write_text(json.dumps(result,indent=2)+'\n');print('M110_SECURITY_WORKFLOW_PASS',arch,len(checks))
