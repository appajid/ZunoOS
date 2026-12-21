#!/usr/bin/env python3
import subprocess,time,tempfile,socket,json,hashlib
from pathlib import Path
from test_graphics import QMP
D=Path('build/m11-translation-thin-arm64').resolve();A=Path('/private/tmp/zuno-m11-trans-thin-active');A.mkdir(exist_ok=True);E=Path('evidence/m11');log=E/'translation-thin.serial.log';assert not log.exists()
for n in ['rootfs.ext4','evidence.vfat']: (D/n).chmod(0o444)
base=Path('build/m11-translation-thin-layer/foreign-amd64.ext4').resolve();assert base.stat().st_mode&0o222==0
for name,src in [('runtime',D/'rootfs.ext4'),('evidence',D/'evidence.vfat'),('x64-layer',base)]:
 out=A/f'{name}.qcow2';assert not out.exists();subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(src),str(out)],check=True,stdout=subprocess.DEVNULL)
with tempfile.TemporaryDirectory(prefix='zuno-m11-trans-') as t:
 t=Path(t);cmd=['qemu-system-aarch64','-machine','virt','-accel','hvf','-cpu','host','-m','1536','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-no-reboot','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test','-kernel',str(D/'vmlinuz'),'-initrd',str(D/'initrd.img'),'-append','root=/dev/vda rw console=ttyAMA0 loglevel=4']
 for name in ['runtime','evidence','x64-layer']:cmd+=['-drive',f'file={A}/{name}.qcow2,format=qcow2,if=virtio,cache=writeback']
 q=port=proc=None
 def read():return log.read_text(errors='replace')
 def send(s):port.sendall((s+'\n').encode())
 def wait(s,seconds):
  end=time.monotonic()+seconds
  while s not in read():assert proc.poll() is None and time.monotonic()<end,s;time.sleep(.2)
 try:
  with log.open('xb') as f:
   proc=subprocess.Popen(cmd,stdout=f,stderr=f,stdin=subprocess.DEVNULL);end=time.monotonic()+20
   while not (t/'qmp').exists():assert time.monotonic()<end;time.sleep(.1)
   q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'));wait('M11_AGENT_READY',240);wait('M8_INVENTORY_SAVED',240);send('TRANSLATE_START');wait('M11_TRANSLATION_BEGIN',120)
   end=time.monotonic()+620
   while time.monotonic()<end:
    if 'M11_TRANSLATED_CLI_DIGEST_MATCH' in read():break
    if 'zuno-m11-translation.service: Failed' in read():break
    time.sleep(1)
   send('TRANSLATE_DIAGNOSTICS');wait('M11_TRANSLATION_DIAGNOSTICS_END',60);send('TRANSLATE_FINISH');wait('M11_TRANSLATION_FINISH_END',90);send('POWEROFF');proc.wait(timeout=120)
  (E/'translation-thin-observations.json').write_text(json.dumps({'cli_digest_match':'M11_TRANSLATED_CLI_DIGEST_MATCH' in read(),'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'command':cmd,'scope':'bounded experiment; independent resource/footprint interpretation required','physical_arm64':'pending'},indent=2)+'\n')
 finally:
  if proc and proc.poll() is None:
   try:
    if port:send('TRANSLATE_DIAGNOSTICS');send('POWEROFF');proc.wait(timeout=45)
   except (OSError,subprocess.TimeoutExpired):pass
   if proc.poll() is None:proc.kill();proc.wait()
  if q:q.close()
  if port:port.close()

# Retain completed experimental overlays on HD2 after shutdown and byte readback.
if proc and proc.returncode==0 and (E/'translation-thin-observations.json').exists():
 copies=[]
 def digest(p):
  h=hashlib.sha256()
  with p.open('rb') as f:
   while b:=f.read(1024*1024):h.update(b)
  return h.hexdigest()
 for name in ['runtime','evidence','x64-layer']:
  src=A/f'{name}.qcow2';dst=D/src.name;assert not dst.exists();subprocess.run(['cp',str(src),str(dst)],check=True);h=digest(src);assert digest(dst)==h
  subprocess.run(['qemu-img','check',str(dst)],check=True,stdout=subprocess.DEVNULL);copies.append({'temporary_ssd':str(src),'retained_hd2':str(dst),'container_sha256':h})
 (E/'translation-thin-retention.json').write_text(json.dumps(copies,indent=2)+'\n')
 print('M11_TRANSLATION_OVERLAYS_RETAINED',flush=True)
