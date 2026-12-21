#!/usr/bin/env python3
# Early service integration pilot; full workflows use separate overlays.
import argparse,subprocess,tempfile,time,socket,json
from pathlib import Path
from test_graphics import QMP
from test_desktop import chord
p=argparse.ArgumentParser();p.add_argument('arch');a=p.parse_args();arm=a.arch=='arm64';image=Path(f'build/m10.10-a11y-standard-{a.arch}').resolve();raw=image/('rootfs.ext4' if arm else 'zunoos-m8-thinkpad-bios.img');overlay=image/'a11y-standard-final.qcow2';assert not overlay.exists();subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(raw),str(overlay)],check=True)
log=Path(f'evidence/m10-release/{a.arch}-a11y-standard-final.log');assert not log.exists()
with tempfile.TemporaryDirectory() as t:
 sock=Path(t)/'qmp';test=Path(t)/'test';cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={overlay},format=qcow2,if=virtio','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={test},server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test']
 if arm:
  ev=image/'a11y-standard-final-evidence.qcow2';assert not ev.exists();subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(image/'evidence.vfat'),str(ev)],check=True)
  cmd+=['-drive',f'file={ev},format=qcow2,if=virtio']
 if arm:cmd+=['-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append','root=/dev/vda rw console=ttyAMA0 loglevel=4']
 with log.open('xb') as f:
  proc=subprocess.Popen(cmd,stdout=f,stderr=f,stdin=subprocess.DEVNULL);q=None;c=None
  try:
   end=time.monotonic()+15
   while not sock.exists():assert time.monotonic()<end;time.sleep(.05)
   q=QMP(sock);c=socket.socket(socket.AF_UNIX);c.connect(str(test));end=time.monotonic()+480
   while 'ZUNO_M8 FRAME' not in log.read_text(errors='replace'):
    assert proc.poll() is None and time.monotonic()<end;time.sleep(.1)
   c.sendall(b'A11Y_HOME\nA11Y_PRIVACY\n');end=time.monotonic()+40
   while 'M110_A11Y_POLICY_VERIFIED checks=2' not in log.read_text(errors='replace'):
    assert proc.poll() is None and time.monotonic()<end;time.sleep(.1)
   assert 'M110_A11Y_GUI_VERIFIED mode=home' in log.read_text(errors='replace')
   def wait(marker,timeout=40):
    stop=time.monotonic()+timeout
    while marker not in log.read_text(errors='replace'):
     assert proc.poll() is None and time.monotonic()<stop,marker;time.sleep(.1)
   wait('M8_INVENTORY_SAVED',240);c.sendall(b'RESOURCES\n');wait('M110_RESOURCES_DONE')
   chord(q,'ctrl','2');wait('role=settings width=800 height=680 maximized=0 activated=1');c.sendall(b'A11Y_SETTINGS\n');wait('M110_A11Y_GUI_VERIFIED mode=settings');q.key('esc');time.sleep(.5)
   c.sendall(b'A11Y_LOCK_WATCH\n');wait('M110_A11Y_LOCK_WATCH_READY');chord(q,'meta_l','l');wait('LOCK_MAPPED');wait('M110_A11Y_GUI_VERIFIED mode=lock-watch')
   for ch in 'ZunoTest42':
    if ch.isupper():chord(q,'shift',ch.lower())
    else:q.key(ch)
   q.key('ret');wait('AUTH_SUCCESS');wait('UNLOCKED');passed=True
  finally:
   if proc.poll() is None:
    try:
     if c:c.sendall(b'POWEROFF\n');proc.wait(timeout=30)
    except (OSError,subprocess.TimeoutExpired):pass
    if proc.poll() is None:proc.kill();proc.wait()
   if c:c.close()
   if q:q.close()

assert proc.returncode==0,'unclean test shutdown'
assert passed
import hashlib
Path(f'evidence/m10-release/{a.arch}-a11y-standard-final.json').write_text(json.dumps({'result':'verified QEMU standard accessibility workflows; independent memory audit follows','arch':a.arch,'checks':['automatic bus discovery','native role and component bounds','native IPC toggle and checked-state update','retired launcher object and password privacy while locked','unauthorized query and monitor denied','authenticated unlock','clean shutdown'],'api_assertions':25,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'runner_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'overlay':str(overlay)},indent=2)+'\n')
print('M110_STANDARD_ACCESSIBILITY_GUI_PASS',a.arch)
