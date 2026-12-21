#!/usr/bin/env python3
"""Two-boot GUI regression on source-rebuilt diagnostic images; no physical claims."""
import argparse,json,subprocess,time,tempfile,hashlib
from pathlib import Path
from test_graphics import QMP
from test_desktop import chord
from test_m8_bios import png
p=argparse.ArgumentParser();p.add_argument('arch',choices=['arm64','amd64']);a=p.parse_args();arch=a.arch;arm=arch=='arm64';out=Path('evidence/rebuild-20261114');image=Path(f'build/desktop-diag7-rebuilt-20261114-{arch}').resolve();root=image/('rootfs.ext4' if arm else 'zunoos-m8-thinkpad-bios.img');w,h=1024,768
runner=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
overlay=image/f'{arch}-workflow.qcow2';assert not overlay.exists();subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(root),str(overlay)],check=True,stdout=subprocess.DEVNULL)
if arm:
 evid=image/f'{arch}-evidence.qcow2';subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(image/'evidence.vfat'),str(evid)],check=True,stdout=subprocess.DEVNULL)
checks=[];shots={};logs=[]
for boot in [1,2]:
 log=out/f'{arch}-boot{boot}.serial.log';assert not log.exists();logs.append(log)
 with tempfile.TemporaryDirectory(prefix='zuno-m10-') as t:
  sock=Path(t)/'qmp';cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={overlay.resolve()},format=qcow2,if=virtio']
  if arm:cmd+=['-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append','root=/dev/vda rw console=ttyAMA0 loglevel=4','-drive',f'file={evid.resolve()},format=qcow2,if=virtio']
  proc=None;q=None
  def read():return log.read_text(errors='replace')
  def wait(marker,timeout=200,count=1):
   until=time.monotonic()+timeout
   while time.monotonic()<until:
    text=read()
    if text.count(marker)>=count:checks.append(f'boot{boot}: '+marker);return text
    if proc.poll() is not None or 'ZUNO_M8 ERROR' in text or 'Kernel panic' in text:raise RuntimeError('guest failure '+str(log))
    time.sleep(.05)
   raise TimeoutError(marker)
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
    q=QMP(sock);wait('ZUNO_M8 FRAME');wait('M8_INVENTORY_SAVED',240)
    ctrl('1');wait('PAGE id=1');key('end')
    if boot==1:
     wait('FILE_SELECTION index=0');shot('fresh-files');key('home');key('ret')
     ctrl('n');typeword('m10-note.txt');key('tab');typeword('ZunoOS M10 persistence test');ctrl('s');wait('FILE_ACTION kind=5 ok=1');key('tab');key('end');key('delete');wait('FILE_ACTION kind=4 ok=1');ctrl('z');wait('TRASH_RESTORE ok=1')
     key('end');key('f2')
     for _ in 'm10-note.txt':key('backspace')
     typeword('renamed.txt');ctrl('r');wait('FILE_ACTION kind=3 ok=1');key('tab');key('tab');key('end');key('ret');before=read().count('FILE_SELECTION index=1');ctrl('s');wait('FILE_ACTION kind=5 ok=0');wait('FILE_SELECTION index=1',count=before+1);shot('restored-note')
     key('f6')
     for _ in range(8):key('f6')
     key('f8');wait('NOTICES count=8');shot('activity')
     ctrl('2');wait('role=settings width=800 height=680 maximized=0 activated=1');key('f10');wait('role=settings width=1024 height=768 maximized=1');key('spc');wait('IPC_APPLIED');shot('settings');key('esc');wait('source=escape');time.sleep(.3)
    else:
     wait('FILE_SELECTION index=1');key('ret');shot('persisted-note')
    poweroff()
  finally:
   if q:q.close()
   if proc and proc.poll() is None:proc.kill();proc.wait()
result={'status':'GUI workflows passed; independent storage audit required','arch':arch,'boots':2,'checks':checks,'serial_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in logs},'screenshots':shots,'runner_start_sha256':runner,'overlay':str(overlay.resolve()),'scope':'New diagnostic baseline built from current source; no physical ARM64 or signed M9 integration claim'}
(out/f'{arch}-workflow.json').write_text(json.dumps(result,indent=2)+'\n');print('REBUILT_GUI_WORKFLOW_PASS',arch,len(checks))
