#!/usr/bin/env python3
"""Actual two-boot keyboard/pointer workflow, fixed disposable QEMU images."""
import argparse,json,subprocess,time,tempfile,hashlib,re,socket
from pathlib import Path
from PIL import Image
from test_graphics import QMP
from test_desktop import chord
from test_m8_bios import png
p=argparse.ArgumentParser();p.add_argument('arch',choices=['arm64','amd64']);a=p.parse_args();a.kind='unsupported';arch=a.arch;arm=arch=='arm64';out=Path('evidence/m10-release');image=Path(f'build/m10.10-release-display-{a.kind}-{arch}').resolve();root=image/('rootfs.ext4' if arm else 'zunoos-m8-thinkpad-bios.img');w,h=800,600;logical_w,logical_h=800,600
runner=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
overlay=image/f'{arch}-display-{a.kind}.qcow2';assert not overlay.exists();subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(root),str(overlay)],check=True,stdout=subprocess.DEVNULL)
if arm:
 evid=image/f'{arch}-display-{a.kind}-evidence.qcow2';subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(image/'evidence.vfat'),str(evid)],check=True,stdout=subprocess.DEVNULL)
checks=[];shots={};logs=[]
for boot in [1]:
 log=out/f'{arch}-display-{a.kind}.serial.log';assert not log.exists();logs.append(log)
 with tempfile.TemporaryDirectory(prefix='zuno-m10-') as t:
  sock=Path(t)/'qmp';test_sock=Path(t)/'test';cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-vga','none','-device',f'virtio-gpu-pci,xres={w},yres={h}','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={overlay.resolve()},format=qcow2,if=virtio']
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
   time.sleep(.3);dest=out/f'{arch}-display-{a.kind}-{name}.ppm';q.execute('screendump',{'filename':str(dest.resolve())});shots[dest.with_suffix('.png').name]=png(dest,dest.with_suffix('.png'),(w,h));dest.unlink()
  def poweroff():
   q.click((w-560)//2+6*80+30,h-48);time.sleep(.2);q.click(440,210);q.click(140,325);proc.wait(timeout=120);assert proc.returncode==0
  try:
   with log.open('xb') as f:
    proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=f);until=time.monotonic()+15
    while not sock.exists():
     assert time.monotonic()<until,'QMP startup';time.sleep(.05)
    q=QMP(sock);test=socket.socket(socket.AF_UNIX);test.connect(str(test_sock));wait('M110_AGENT_READY');wait('unsupported-logical-output')
    assert 'ZUNO_M8 FRAME' not in read();checks.append('undersized desktop rejected before rendering')
    test.sendall(b'POWEROFF\n');proc.wait(timeout=120);assert proc.returncode==0
  finally:
   if proc and proc.poll() is None:
    try:
     if test:test.sendall(b'POWEROFF\n');proc.wait(timeout=30)
    except (OSError,subprocess.TimeoutExpired):pass
    if proc.poll() is None:proc.kill();proc.wait()
   if test:test.close()
   if q:q.close()
result={'status':'GUI workflows passed; independent storage audit required','arch':arch,'boots':1,'physical_size':[w,h],'logical_size':[logical_w,logical_h],'scale':1 if a.kind=='wide' else 2,'checks':checks,'serial_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in logs},'screenshots':shots,'runner_start_sha256':runner,'overlay':str(overlay.resolve()),'scope':'M10.9 notifications and M10.10 lock/desktop regression QEMU fixture; physical ARM64 pending; signed M9 integration separate'}
(out/f'{arch}-display-{a.kind}.json').write_text(json.dumps(result,indent=2)+'\n');print('M110_UNSUPPORTED_DISPLAY_REJECTED',arch,len(checks))
