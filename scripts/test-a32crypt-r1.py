from pathlib import Path
import subprocess,tempfile,time,json,sys,hashlib
from test_graphics import QMP
a,mode=sys.argv[1:];assert a in ['arm64','amd64'] and mode in ['keyfail','headerfail','retry'];arm=a=='arm64';E=Path('evidence/a3.2-crypt-r1');D=Path('build/a32crypt-r1-'+a).resolve();log=E/(a+'-'+mode+'.serial.log');assert not log.exists();keys=json.loads(Path('config/a24-credentials.local.json').read_text())[a]
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with tempfile.TemporaryDirectory(prefix='space-vm-') as td:
 t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-nographic','-monitor','none','-nic','none','-no-reboot','-qmp',f'unix:{t}/qmp,server=on,wait=off','-drive',f'file={D}/{mode}-stage.img,format=raw,if=virtio,cache=writeback','-kernel',str(D/'vmlinuz'),'-initrd',str(D/'initrd.img'),'-append',f'root=/dev/vda{1 if not arm else ""} rw rootfstype=ext4 console={"ttyAMA0" if arm else "ttyS0"} init=/usr/lib/zunoos/cryptfault-init loglevel=4','-virtfs','local,path=/Volumes/Macintosh HD2/ZunoOS,mount_tag=m12storage,security_model=none','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng'];p=q=None
 def text():return log.read_text(errors='replace')
 def wait(marker,seconds=2400):
  end=time.monotonic()+seconds
  while marker not in text():assert p.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
 try:
  with log.open('xb') as out:
   p=subprocess.Popen(cmd,stdout=out,stderr=out,stdin=subprocess.PIPE)
   end=time.monotonic()+60
   while q is None:
    assert p.poll() is None and time.monotonic()<end
    if (t/'qmp').exists():
     try:q=QMP(t/'qmp')
     except (FileNotFoundError,ConnectionRefusedError):pass
    if q is None:time.sleep(.1)
   if mode=='retry':wait('CRYPT_REUSE_REFUSED',240)
   for prompt,key in [('Disk unlock: ','disk'),('Confirm disk unlock: ','disk'),('Recovery: ','recovery'),('Confirm recovery: ','recovery'),('Desktop password: ','login'),('Confirm desktop password: ','login')]:
    wait(prompt,240);p.stdin.write((keys[key]+'\n').encode());p.stdin.flush();time.sleep(.2)
   wait('CRYPT_RETRY_PASS' if mode=='retry' else 'CRYPT_CLEANUP_PASS');p.wait(timeout=120);assert p.returncode==0
  s=text();assert 'CRYPT_EXIT=0' in s and 'reboot: Power down' in s and all(v not in s for v in keys.values())
  if mode=='retry':
   assert 'M12_INSTALL_COMPLETE' in s and 'CRYPT_INJECTED_' not in s
   hashes={name:sha(D/(name+'.img.partial')) for name in ['keyfail','headerfail']}
   for name,h in hashes.items():assert h==json.loads((E/(a+'-'+name+'-runtime.json')).read_text())['partial_sha256']
   cap=None
  else:
   marker='CRYPT_INJECTED_KEY_ADD_FAILURE' if mode=='keyfail' else 'CRYPT_INJECTED_HEADER_BACKUP_FAILURE'
   assert marker in s and 'M12_INSTALL_COMPLETE' not in s and 'M12_INSTALL_PHASE state_finalized' not in s
   cap=sha(D/(mode+'.img.partial'));hashes={mode:cap}
  (E/(a+'-'+mode+'-runtime.json')).write_text(json.dumps({'result':'verified','arch':a,'mode':mode,'command':cmd,'serial_sha256':sha(log),'controller_sha256':sha(Path(__file__)),'partial_sha256':cap,'secrets_not_logged':True,'clean_shutdown':True,'actual_power_cut':False,'retained_hashes':hashes},indent=2)+'\n');print('CRYPT_QEMU_PASS',a,mode,flush=True)
 finally:
  if p and p.poll() is None:
   if q:
    try:q.execute('quit');p.wait(timeout=15)
    except Exception:pass
   if p.poll() is None:p.terminate();p.wait(timeout=15)
  if q:q.close()
