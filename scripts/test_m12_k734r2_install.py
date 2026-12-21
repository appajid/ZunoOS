#!/usr/bin/env python3
import sys,subprocess,json,tempfile,time
from pathlib import Path
from test_graphics import QMP
arch=sys.argv[1];assert arch in ['arm64','amd64'];arm=arch=='arm64';E=Path('evidence/m12-k734r2');D=Path(f'build/m12-k734r2-stage-{arch}').resolve();A=Path(f'build/m12-k734r2-{arch}').resolve();raw=D/'stage.img';disk=A/'installer-live.qcow2';assert not disk.exists();subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(raw),str(disk)],check=True)
with tempfile.TemporaryDirectory(prefix='zuno-m12-') as t:
 t=Path(t);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-nographic','-monitor','none','-nic','none','-no-reboot','-qmp',f'unix:{t}/qmp,server=on,wait=off','-drive',f'file={disk},format=qcow2,if=virtio,cache=writeback','-kernel',str(D/'vmlinuz'),'-initrd',str(D/'initrd.img'),'-append',f'root=/dev/vda{1 if not arm else ""} rw rootfstype=ext4 console={"ttyAMA0" if arm else "ttyS0"} init=/usr/lib/zunoos/m12-install-fixture loglevel=4','-virtfs','local,path=/Volumes/Macintosh HD2/ZunoOS,mount_tag=m12storage,security_model=none','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 log=E/f'{arch}-installation.serial.log';assert not log.exists();q=p=None
 try:
  with log.open('xb') as f:
   p=subprocess.Popen(cmd,stdout=f,stderr=f,stdin=subprocess.DEVNULL);end=time.monotonic()+30
   while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
   q=QMP(t/'qmp');end=time.monotonic()+2400
   while p.poll() is None:
    assert 'Kernel panic' not in log.read_text(errors='replace'),'installer kernel panic; retained evidence';assert q.execute('query-status')['status'] not in ['io-error','internal-error'];assert time.monotonic()<end,'installation deadline';time.sleep(1)
   assert p.returncode==0
  s=log.read_text(errors='replace');assert 'M12_INSTALL_FIXTURE_PASS' in s and s.count('M12_INSTALL_COMPLETE')==2
  for n in ['cancel','digest','arch','existing','symlink','undersized','credentials']:assert 'M12_INSTALL_GUARD_PASS='+n in s
  (E/f'{arch}-installation.json').write_text(json.dumps({'result':'verified','arch':arch,'two_installs':True,'seven_guard_cases':True,'command':cmd,'physical_arm64':'pending'},indent=2)+'\n')
 finally:
  if p and p.poll() is None:p.kill();p.wait()
  if q:q.close()
print('M12_INSTALL_QEMU_PASS',arch)
