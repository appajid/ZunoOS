#!/usr/bin/env python3
"""Independent ordinary-boot pointer hit-region checks, excluded from RAM statistics."""
import argparse,json,re,subprocess,tempfile,time
from pathlib import Path
from test_desktop import REPO,QMP,png_from_ppm,digest,geometry,switch_minimized
from audit_desktop import no_helper

def run(arch,image,out):
 out.mkdir(parents=True,exist_ok=True);stem=f'{arch}-buttons';log=out/f'{stem}.serial.log';result=out/f'{stem}.json'
 if log.exists() or result.exists():raise ValueError('existing evidence')
 subprocess.run([str(REPO/'target/release/zuno'),'verify',str(image)],check=True)
 runner=digest(Path(__file__));helper=digest(REPO/'scripts/test_desktop.py');png_helper=digest(REPO/'scripts/test_graphics.py')
 with tempfile.TemporaryDirectory(prefix='zuno-m6-buttons-',dir='/tmp') as tmp:
  sock=Path(tmp)/'qmp.sock';cmd=['qemu-system-x86_64' if arch=='amd64' else 'qemu-system-aarch64','-accel','tcg','-smp','2','-m','1024','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-snapshot','-machine','q35' if arch=='amd64' else 'virt','-cpu','max' if arch=='amd64' else 'cortex-a72','-vga','none','-device','virtio-gpu-pci','-device','qemu-xhci,id=xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image.resolve()}/rootfs.ext4,format=raw,if=virtio','-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append',f'root=/dev/vda rw console={"ttyS0" if arch=="amd64" else "ttyAMA0"} loglevel=4']
  process=None;qmp=None;shots={}
  def read():return log.read_text(errors='replace').replace('\r','')
  def wait(pattern,count=1):
   end=time.monotonic()+90
   while time.monotonic()<end:
    text=read();no_helper(text)
    if 'ZUNO_M6 ERROR' in text or 'Fontconfig error:' in text or process.poll() is not None:raise RuntimeError('button guest failure')
    if len(re.findall(pattern,text))>=count:return text
    time.sleep(.05)
   raise TimeoutError(pattern)
  def shot(phase):
   time.sleep(.35);p=out/f'{stem}-{phase}.ppm';qmp.execute('screendump',{'filename':str(p.resolve())});shots[phase]=png_from_ppm(p,p.with_suffix('.png'));p.unlink();return p.with_suffix('.png')
  try:
   with log.open('xb') as output:
    process=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=output,stderr=output)
    end=time.monotonic()+15
    while not sock.exists():
     if time.monotonic()>end:raise TimeoutError('QMP')
     time.sleep(.05)
    qmp=QMP(sock);wait(r'FRAME mono=[\d.]+ width=720 height=480');qmp.key('ret');wait(r'FRAME mono=[\d.]+ width=800 height=680');wait(r'FOCUS_ENTER mono=[\d.]+ role=settings')
    before=geometry(shot('normal'));qmp.click(before['x']+676,before['y']+60);wait(r'role=settings width=1024 height=768 maximized=1');maximized=geometry(shot('maximized'),1024,768)
    qmp.click(900,60);wait(r'WINDOW_REQUEST mono=[\d.]+ action=restore');time.sleep(.2);restored=geometry(shot('restored'))
    if restored!=before or maximized['x']!=0 or maximized['y']!=0:raise ValueError('pointer maximize/restore geometry')
    qmp.click(restored['x']+620,restored['y']+60);wait(r'WINDOW_REQUEST mono=[\d.]+ action=minimize');shot('minimized');switch_minimized(qmp);wait(r'FOCUS_ENTER mono=[\d.]+ role=settings',2)
    qmp.click(restored['x']+736,restored['y']+60);wait(r'LOGOUT mono=[\d.]+ source=pointer');wait(r'EXIT mono=[\d.]+ clean=1');switch_minimized(qmp);wait(r'FOCUS_ENTER mono=[\d.]+ role=launcher',2);shot('closed')
    process.terminate();process.wait(timeout=5)
    text=read();pids=re.findall(r'zuno-settings\[(\d+)\]: ZUNO_M6 CONNECTED .*uid=993',text)
    if len(pids)!=1 or re.findall(r'WINDOW_REQUEST mono=[\d.]+ action=(\w+)',text)!=['maximize','restore','minimize'] or 'M6_COLLECTOR_DISABLED' not in text:raise ValueError('button workflow proof')
    result.write_text(json.dumps(dict(arch=arch,command=cmd,pid=int(pids[0]),geometry=before,restored=restored,maximized=maximized,screenshots=shots,serial_sha256=digest(log),runner_sha256=runner,helper_sha256=helper,png_helper_sha256=png_helper,image_manifest_sha256=digest(image/'SHA256SUMS')),indent=2)+'\n');print('M6_WINDOW_BUTTONS_PASS '+arch,flush=True)
  finally:
   if qmp:qmp.close()
   if process and process.poll() is None:process.kill();process.wait()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('arch',choices=['amd64','arm64']);p.add_argument('image',type=Path);p.add_argument('output',type=Path);a=p.parse_args();run(a.arch,a.image,a.output)
