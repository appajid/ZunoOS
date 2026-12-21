#!/usr/bin/env python3
"""QEMU-only regression of saved transfer failure diagnostics on final images."""
import argparse,json,subprocess,tempfile,time
from pathlib import Path
from test_graphics import QMP
from test_desktop import chord
from test_m8_bios import digest,png
p=argparse.ArgumentParser();p.add_argument('arch',choices=['amd64','arm64']);p.add_argument('--rebuild',action='store_true',help='Test the separately identified 20261114 source rebuild');a=p.parse_args()
arm=a.arch=='arm64';image=Path(('build/desktop-diag7-rebuilt-20261114-' if a.rebuild else 'build/desktop-diag7-')+a.arch).resolve();out=Path('evidence/rebuild-20261114' if a.rebuild else 'evidence/m8-thinkpad-round5').resolve();label=('rebuilt-diagnostics-' if a.rebuild else 'diagnostics3-')+a.arch
root=image/('rootfs.ext4' if arm else 'zunoos-m8-thinkpad-bios.img');overlay=(image if a.rebuild else out)/(label+'.qcow2');log=out/(label+'.serial.log')
assert not overlay.exists() and not log.exists()
subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(root),str(overlay)],check=True,stdout=subprocess.DEVNULL)
with tempfile.TemporaryDirectory(prefix='zuno-wifi-',dir='/tmp') as t:
 sock=Path(t)/'qmp'
 cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-accel','tcg','-machine','virt' if arm else 'q35','-cpu','cortex-a72' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={overlay},format=qcow2,if=virtio']
 if arm:
  evid=(image if a.rebuild else out)/(label+'-evidence.qcow2');subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(image/'evidence.vfat'),str(evid)],check=True,stdout=subprocess.DEVNULL)
  cmd+=['-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append','root=/dev/vda rw console=ttyAMA0 loglevel=4','-drive',f'file={evid},format=qcow2,if=virtio']
 proc=None;q=None
 def wait(marker,count=1,timeout=240):
  end=time.monotonic()+timeout
  while time.monotonic()<end:
   s=log.read_text(errors='replace')
   if s.count(marker)>=count:return
   if proc.poll() is not None or 'Kernel panic' in s:raise RuntimeError('guest failure')
   time.sleep(.1)
  raise TimeoutError(marker)
 def text(s):
  for c in s:
   if c==':':chord(q,'shift','semicolon')
   else:q.key({'/':'slash','.':'dot','-':'minus'}.get(c,c))
 try:
  with log.open('xb') as f:
   proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=f)
   end=time.monotonic()+15
   while not sock.exists():
    if time.monotonic()>end:raise TimeoutError('QMP')
    time.sleep(.05)
   q=QMP(sock);wait('ZUNO_M8 FRAME');wait('M8_INVENTORY_SAVED')
   q.key('ret');wait('role=settings width=800 height=680 maximized=0 activated=1');time.sleep(.4);q.key('f10');wait('role=settings width=1024 height=768 maximized=1');q.key('esc');wait('source=escape')
   chord(q,'ctrl','alt','f2');time.sleep(1);q.key('3');q.key('ret');time.sleep(.3);text('lo');q.key('ret');time.sleep(1);text('http://127.0.0.1:9/network-test.bin');q.key('ret');time.sleep(5)
   dbg=out/(label+'-input.ppm');q.execute('screendump',{'filename':str(dbg)});png(dbg,dbg.with_suffix('.png'),(1024,768));dbg.unlink()
   # Manual collection writes to tty2, not the serial journal; audit saved FAT logs.
   time.sleep(3)
   ppm=out/(label+'.ppm');q.execute('screendump',{'filename':str(ppm)});png(ppm,ppm.with_suffix('.png'),(1024,768));ppm.unlink()
   q.key('ret');time.sleep(.3);q.key('6');q.key('ret');proc.wait(timeout=90)
  assert proc.returncode==0
  (out/(label+'.json')).write_text(json.dumps({'result':'boot_window_and_failure_collection_passed','arch':a.arch,'scope':'QEMU; no physical Wi-Fi or sleep claim; saved log audit separate','source_sha256':digest(root),'serial_sha256':digest(log),'runner_sha256':digest(Path(__file__))},indent=2)+'\n')
  print('DIAGNOSTIC_QMP_PASSED '+a.arch)
 finally:
  if q:q.close()
  if proc and proc.poll() is None:proc.kill();proc.wait()
