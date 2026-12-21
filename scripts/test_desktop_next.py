#!/usr/bin/env python3
"""Desktop expansion workflows through actual QMP keyboard/pointer events. No physical claims."""
import argparse,json,subprocess,time,tempfile,re
from pathlib import Path
from test_graphics import QMP
from test_desktop import chord
from test_m8_bios import digest,png

def run(a):
 out=a.output;out.mkdir(parents=True,exist_ok=True);log=out/(a.label+'.serial.log');result=out/(a.label+'.json')
 if log.exists() or result.exists():raise ValueError('existing evidence')
 image=a.image.resolve();arm=a.arch=='arm64';root=image/'rootfs.ext4' if arm else image/'zunoos-m8-thinkpad-bios.img'
 overlay=out/(a.label+'.qcow2');subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(root),str(overlay)],check=True,stdout=subprocess.DEVNULL)
 with tempfile.TemporaryDirectory(prefix='zuno-next-',dir='/tmp') as t:
  sock=Path(t)/'qmp';cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-accel','tcg','-machine','virt' if arm else 'q35','-cpu','cortex-a72' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={overlay.resolve()},format=qcow2,if=virtio']
  cmd+=['-audiodev','none,id=a0','-device','intel-hda','-device','hda-duplex,audiodev=a0']
  if arm:
   evid=out/(a.label+'-evidence.qcow2');subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(image/'evidence.vfat'),str(evid)],check=True,stdout=subprocess.DEVNULL)
   cmd+=['-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append','root=/dev/vda rw console=ttyAMA0 loglevel=4','-drive',f'file={evid.resolve()},format=qcow2,if=virtio']
  proc=None;q=None;shots={};checks=[]
  def read():return log.read_text(errors='replace')
  def wait(marker,timeout=180,count=1):
   end=time.monotonic()+timeout
   while time.monotonic()<end:
    s=read()
    if s.count(marker)>=count:checks.append(marker);return s
    if proc.poll() is not None or 'ZUNO_M8 ERROR' in s or 'Kernel panic' in s:raise RuntimeError('Guest failure '+str(log))
    time.sleep(.1)
   raise TimeoutError(marker)
  def click(x,y):q.click(x,y)
  def dock(i):click(232+i*80+30,720);time.sleep(.3)
  def shot(name):time.sleep(.5);p=out/f'{a.label}-{name}.ppm';q.execute('screendump',{'filename':str(p.resolve())});shots[name]=png(p,p.with_suffix('.png'),(1024,768));p.unlink()
  def typeword(s):
   for c in s:q.key('dot' if c=='.' else 'spc' if c==' ' else c)
  def name(old,new):click(330,170);[q.key('backspace') for _ in old];typeword(new)
  try:
   with log.open('xb') as f:
    proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=f)
    end=time.monotonic()+15
    while not sock.exists():
     if time.monotonic()>end:raise TimeoutError('QMP')
     time.sleep(.05)
    q=QMP(sock);wait('ZUNO_M8 FRAME');shot('workspace');wait('M8_INVENTORY_SAVED',240)
    q.key('ret');wait('role=settings width=800 height=680 maximized=0 activated=1');time.sleep(.4);q.key('f10');wait('F10_DELIVERED');wait('role=settings width=1024 height=768 maximized=1');q.key('spc');wait('reduced_motion=1 commits=1');shot('settings');q.key('esc');wait('source=escape');time.sleep(.7)
    dock(1);wait('PAGE id=1');name('New folder','test');click(242,628);wait('FILE_ACTION kind=2 ok=1');click(52,628);time.sleep(.3);click(147,628);time.sleep(.3);click(50,155);name('test','renamed');click(337,628);wait('FILE_ACTION kind=3 ok=1');click(432,628);wait('FILE_ACTION kind=4 ok=1');name('renamed','note.txt');click(527,628);wait('FILE_ACTION kind=5 ok=1');shot('files')
    dock(3);wait('PAGE id=2');wait('CONTROL_REPLY ok=1');shot('network')
    dock(4);wait('PAGE id=3');time.sleep(.4);click(320,200);time.sleep(.8);shot('audio')
    dock(6);wait('PAGE id=5');click(440,210);shot('power-confirm');click(380,325);shot('power-cancel')
    dock(5);wait('PAGE id=4');time.sleep(1)
    if a.windows:
     click(80,210);wait('ZUNO_WINDOWS INSTALLED',300);click(230,210);wait('ZUNO_WINDOWS LAUNCH');time.sleep(5);shot('windows');chord(q,'alt','tab');time.sleep(.7);click(360,210);time.sleep(3);click(515,210);wait('ZUNO_WINDOWS REMOVED',180);shot('windows-removed')
    else:click(80,210);time.sleep(1);shot('windows-unavailable')
    dock(0);click(950,35);shot('wallpaper')
    # Record the explicit-dB audio diagnostic on the virtual sound device.
    chord(q,'ctrl','alt','f2');time.sleep(1);q.key('4');q.key('ret');time.sleep(.5)
    q.key('0');q.key('ret');q.key('0');q.key('ret');q.key('ret');time.sleep(20)
    typeword('unknown');q.key('ret');time.sleep(.5);q.key('ret');time.sleep(.5)
    chord(q,'ctrl','alt','f1');time.sleep(.5)
    # Exercise the opt-in kernel function-key recorder while the desktop is active.
    chord(q,'ctrl','alt','f2');time.sleep(1);q.key('7');q.key('ret');time.sleep(.5);q.key('ret');time.sleep(3);q.key('f10');time.sleep(24);shot('keytrace-menu');q.key('ret');time.sleep(.3)
    chord(q,'ctrl','alt','f1');time.sleep(.7);dock(6);click(440,210);click(140,325);proc.wait(timeout=120)
   if proc.returncode:raise ValueError('unclean shutdown')
   row={'scope':'QEMU software workflows only; physical hardware remains unverified','arch':a.arch,'command':cmd,'source_image_sha256':digest(root),'serial_sha256':digest(log),'screenshots':shots,'checks':checks,'runner_sha256':digest(Path(__file__)),'overlay':str(overlay.resolve())}
   result.write_text(json.dumps(row,indent=2)+'\n');print(json.dumps({'result':'passed','arch':a.arch,'checks':len(checks)}))
  finally:
   if q:q.close()
   if proc and proc.poll() is None:proc.kill();proc.wait()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('arch',choices=['amd64','arm64']);p.add_argument('image',type=Path);p.add_argument('output',type=Path);p.add_argument('label');p.add_argument('--windows',action='store_true');run(p.parse_args())
