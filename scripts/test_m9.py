#!/usr/bin/env python3
"""Real QEMU firmware/GRUB/RAUC update tests; never controls physical storage."""
import argparse,json,subprocess,tempfile,time,hashlib,shutil
from pathlib import Path
from test_graphics import QMP
from storage_paths import require_regular_image
p=argparse.ArgumentParser();p.add_argument('arch',choices=['amd64','arm64']);p.add_argument('case',choices=['baseline','bad-signature','wrong-arch','valid','failed-boot','interrupted']);p.add_argument('label');p.add_argument('--image',type=Path);p.add_argument('--cut-pattern',default='60% Copying image to rootfs.1');a=p.parse_args()
repo=Path.cwd();assert shutil.disk_usage(repo).free >= 1024**3,'Need at least 1 GiB host free space for one disposable test';out=repo/'evidence/m9';image=(a.image or repo/f'build/m9-{a.arch}/{a.case}.img').resolve();bundles=repo/f'build/m9-{a.arch}/bundles';arm=a.arch=='arm64';logs=[];cut=False
image = require_regular_image(image, repo/f'build/m9-{a.arch}')
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for attempt in range(2 if a.case=='interrupted' else 1):
 log=out/f'{a.label}-{attempt}.serial.log';assert not log.exists();logs.append(log)
 with tempfile.TemporaryDirectory(prefix='zuno-m9-',dir='/tmp') as t:
  sock=Path(t)/'qmp';cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writethrough','-fsdev',f'local,id=bundles,path={bundles},security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=bundles,mount_tag=m9bundles']
  if arm:
   variables=Path(t)/'uefi-vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(variables)],check=True)
   cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={variables}']
  proc=None;q=None
  try:
   with log.open('xb') as f:
    proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=f)
    end=time.monotonic()+15
    while not sock.exists():
     if proc.poll() is not None:raise RuntimeError(log.read_text(errors='replace'))
     if time.monotonic()>end:raise TimeoutError('QMP')
     time.sleep(.05)
    q=QMP(sock);end=time.monotonic()+480;next_status=0
    while proc.poll() is None:
     s=log.read_text(errors='replace')
     if time.monotonic()>=next_status:
      state=q.execute('query-status')['status'];assert state not in ('io-error','internal-error'),'QEMU storage/runtime error: '+state;next_status=time.monotonic()+1
     if a.case=='interrupted' and attempt==0 and a.cut_pattern in s:
      q.execute('stop');q.execute('quit');cut=True;break
     if 'ZUNO_M9 NO_BOOTABLE_SLOT' in s:raise RuntimeError('no bootable slot: '+str(log))
     if 'grub rescue>' in s:raise RuntimeError('GRUB rescue: '+str(log))
     if 'You are in emergency mode' in s:raise RuntimeError('guest emergency mode: '+str(log))
     if 'ZUNO_M9_TEST FAIL_' in s:raise RuntimeError('guest test failure: '+str(log))
     if time.monotonic()>end:raise TimeoutError('M9 guest: '+str(log))
     time.sleep(.02)
    proc.wait(timeout=30)
   if a.case=='interrupted' and attempt==0:
    assert cut,'No injected power loss observed'
   else:
    assert proc.returncode==0,'unclean hypervisor exit'
    assert f'PASS case={a.case}' in log.read_text(errors='replace'),'No guest pass marker'
  finally:
   if q:q.close()
   if proc and proc.poll() is None:proc.kill();proc.wait()
result={'result':'guest_passed_pending_independent_disk_audit','scope':'QEMU test storage, not physical hardware','arch':a.arch,'case':a.case,'power_cut_injected':cut,'disk':str(image),'serial_sha256':{p.name:digest(p) for p in logs},'command':cmd,'runner_sha256':digest(Path(__file__))}
(out/(a.label+'.json')).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'arch':a.arch,'case':a.case,'result':'guest-passed'}))
