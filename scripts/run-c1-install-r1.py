from pathlib import Path
import subprocess,tempfile,time,json,sys,hashlib
from test_graphics import QMP
a=sys.argv[1];assert a in ['arm64','amd64'];arm=a=='arm64';E=Path('evidence/c1-r1');D=Path('build/c1-r2-'+a).resolve();log=E/(a+'-install.serial.log');assert not log.exists();keys=json.loads(Path('config/c1-credentials.local.json').read_text())[a]
with tempfile.TemporaryDirectory(prefix='c1-install-') as td:
 t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-nographic','-monitor','none','-nic','none','-no-reboot','-qmp',f'unix:{t}/qmp,server=on,wait=off','-drive',f'file={D}/install-stage.img,format=raw,if=virtio,cache=writeback','-kernel',str(D/'vmlinuz'),'-initrd',str(D/'initrd.img'),'-append',f'root=/dev/vda{1 if not arm else ""} rw rootfstype=ext4 console={"ttyAMA0" if arm else "ttyS0"} init=/usr/lib/zunoos/c1-install-init loglevel=4','-fsdev',f'local,id=c1,path={D},security_model=none','-device','virtio-9p-pci,fsdev=c1,mount_tag=c1install','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng'];p=q=None
 def text():return log.read_text(errors='replace')
 def wait(s,seconds=3600):
  end=time.monotonic()+seconds
  while s not in text():assert p.poll() is None and time.monotonic()<end,s;time.sleep(.1)
 try:
  with log.open('xb') as out:
   p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out);end=time.monotonic()+60
   while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
   q=QMP(t/'qmp');wait('C1_FRESH_PROVISION_BEGIN')
   for prompt,key in [('Disk unlock: ','disk'),('Confirm disk unlock: ','disk'),('Recovery: ','recovery'),('Confirm recovery: ','recovery'),('Desktop password: ','login'),('Confirm desktop password: ','login'),('QA recovery unlock: ','recovery')]:
    wait(prompt);p.stdin.write((keys[key]+'\n').encode());p.stdin.flush();time.sleep(.2)
   wait('C1_FRESH_PROVISION_PASS');p.wait(timeout=120);assert p.returncode==0
  s=text();assert all(v not in s for v in keys.values()) and 'reboot: Power down' in s and (D/'normal.img').exists() and (D/'normal.luks-header').exists()
  (E/(a+'-install-runtime.json')).write_text(json.dumps({'result':'verified fresh regular-image provisioning in native QEMU','arch':a,'command':cmd,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'credentials_not_logged':True,'random_per_ABI_credentials':True,'QA_public_note_seeded_after_provisioning':True,'independent_rescue_qualification':False},indent=2)+'\n');print('C1_FRESH_INSTALL_PASS',a,flush=True)
 finally:
  if p and p.poll() is None:
   if q:
    try:q.execute('system_powerdown');p.wait(timeout=30)
    except Exception:pass
   if p.poll() is None:p.terminate();p.wait(timeout=15)
  if q:q.close()
