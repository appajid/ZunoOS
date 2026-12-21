#!/usr/bin/env python3
"""Real systemd delayed-compositor readiness regression on isolated test-only clones."""
import argparse,json,subprocess,tempfile,time,re,hashlib
from pathlib import Path
from test_graphics import QMP
from test_m8_bios import png
p=argparse.ArgumentParser();p.add_argument('arch',choices=['arm64','amd64']);a=p.parse_args();arch=a.arch;arm=arch=='arm64'
out=Path('evidence/m10.4');image=Path(f'build/m10.4-startup-stress-{arch}').resolve();root=image/('rootfs.ext4' if arm else 'zunoos-m8-thinkpad-bios.img');overlay=image/'startup-stress.qcow2';log=out/f'{arch}-startup-stress.serial.log'
assert not overlay.exists() and not log.exists();subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(root),str(overlay)],check=True,stdout=subprocess.DEVNULL)
if arm:
 evidence=image/'stress-evidence.qcow2';subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(image/'evidence.vfat'),str(evidence)],check=True,stdout=subprocess.DEVNULL)
with tempfile.TemporaryDirectory(prefix='m104-startup-') as t:
 sock=Path(t)/'qmp';cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={overlay},format=qcow2,if=virtio']
 if arm:cmd+=['-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append','root=/dev/vda rw console=ttyAMA0 loglevel=4','-drive',f'file={evidence},format=qcow2,if=virtio']
 proc=None;q=None
 def wait(marker,timeout=240):
  end=time.monotonic()+timeout
  while time.monotonic()<end:
   text=log.read_text(errors='replace')
   if marker in text:return text
   if proc.poll() is not None or 'Kernel panic' in text or 'ZUNO_M8 ERROR' in text:raise RuntimeError('stress guest failure')
   time.sleep(.1)
  raise TimeoutError(marker)
 try:
  with log.open('xb') as f:
   proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=f);end=time.monotonic()+15
   while not sock.exists():
    if time.monotonic()>end:raise TimeoutError('QMP')
    time.sleep(.05)
   q=QMP(sock);wait('M104_TEST_ONLY_WESTON_DELAY_BEGIN');text=wait('ZUNO_M8 FRAME');count=int(re.search(r'M104_WAYLAND_SOCKET_READY checks=(\d+)',text)[1]);assert count>=200,'stress did not exceed the legacy probe limit'
   q.key('f9');wait('RECENT_VIEW count=0');ppm=out/f'{arch}-startup-stress.ppm';q.execute('screendump',{'filename':str(ppm.resolve())});png(ppm,ppm.with_suffix('.png'),(1024,768));ppm.unlink()
   q.click(742,720);time.sleep(.2);q.click(440,210);q.click(140,325);proc.wait(timeout=120);assert proc.returncode==0
  result={'result':'verified','arch':arch,'scope':'test-only 20-second compositor delay; normal master has no delay','socket_probes':count,'legacy_limit':200,'desktop_and_recent_reached':True,'clean_poweroff':True,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'runner_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
  (out/f'{arch}-startup-stress.json').write_text(json.dumps(result,indent=2)+'\n');print('M104_DELAYED_STARTUP_QEMU_PASS',arch,count)
 finally:
  if q:q.close()
  if proc and proc.poll() is None:proc.kill();proc.wait()
