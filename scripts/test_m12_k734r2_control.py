#!/usr/bin/env python3
"""Fresh unencrypted native-only M10 A/B control, matching QEMU RAM/CPU/display."""
import sys,tempfile,subprocess,time,socket,json
from pathlib import Path
from test_graphics import QMP
arch=sys.argv[1];assert arch in ['arm64','amd64'];arm=arch=='arm64';src=Path('build/m10-ab2-arm64/zunoos-m9-ab.img' if arm else 'build/m10-ab4-amd64/zunoos-m9-ab.img').resolve();dst=Path(f'build/m12-k734r2-{arch}/native-ab-control-r2.img').resolve();assert not dst.exists();subprocess.run(['cp','-c',str(src),str(dst)],check=True);dst.chmod(0o600);E=Path('evidence/m12-k734r2');log=E/f'{arch}-control.serial.log';assert not log.exists()
with tempfile.TemporaryDirectory(prefix='zuno-m12-ctl-') as t:
 t=Path(t);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={dst},format=raw,if=virtio,cache=writeback','-fsdev',f'local,id=bundles,path={src.parent}/bundles,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=bundles,mount_tag=m9bundles','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 if arm:
  v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
 p=q=port=None
 try:
  with log.open('xb') as f:
   p=subprocess.Popen(cmd,stdout=f,stderr=f,stdin=subprocess.DEVNULL);end=time.monotonic()+30
   while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
   q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'));end=time.monotonic()+500
   while 'M10_AB_DESKTOP_READY' not in log.read_text(errors='replace'):
    assert p.poll() is None and time.monotonic()<end;assert q.execute('query-status')['status'] not in ['io-error','internal-error'];time.sleep(1)
   port.sendall(b'POWEROFF\n');p.wait(timeout=90);assert p.returncode==0
  s=log.read_text(errors='replace');assert 'IDLE_SAMPLE=3' in s and 'UPDATER_IDLE_NO_DAEMON' in s
  (E/f'{arch}-control.json').write_text(json.dumps({'result':'verified baseline observation','source':str(src),'command':cmd,'native_ab_m10_control':True},indent=2)+'\n')
 finally:
  if p and p.poll() is None:p.kill();p.wait()
  if port:port.close()
  if q:q.close()
print('M12_NATIVE_AB_CONTROL_PASS',arch)
