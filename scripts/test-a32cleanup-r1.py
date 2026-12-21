from pathlib import Path
import subprocess,tempfile,time,json,sys,hashlib
from test_graphics import QMP
a,mode=sys.argv[1:];assert a in ['arm64','amd64'] and mode in ['unlinkfail','syncfail','retry'];arm=a=='arm64';E=Path('evidence/a3.2-cleanup-r1');D=Path('build/a32cleanup-r1-'+a).resolve();log=E/(a+'-'+mode+'.serial.log');assert not log.exists();keys=json.loads(Path('config/a24-credentials.local.json').read_text())[a]
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with tempfile.TemporaryDirectory(prefix='cleanup-vm-') as td:
 t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-nographic','-monitor','none','-nic','none','-no-reboot','-qmp',f'unix:{t}/qmp,server=on,wait=off','-drive',f'file={D}/{mode}-stage.img,format=raw,if=virtio,cache=writeback','-kernel',str(D/'vmlinuz'),'-initrd',str(D/'initrd.img'),'-append',f'root=/dev/vda{1 if not arm else ""} rw rootfstype=ext4 console={"ttyAMA0" if arm else "ttyS0"} init=/usr/lib/zunoos/cleanup-init loglevel=4','-virtfs','local,path=/Volumes/Macintosh HD2/ZunoOS,mount_tag=m12storage,security_model=none','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng'];p=q=None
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
   if mode=='retry':wait('CLEANUP_REUSE_REFUSED',240)
   for prompt,key in [('Disk unlock: ','disk'),('Confirm disk unlock: ','disk'),('Recovery: ','recovery'),('Confirm recovery: ','recovery'),('Desktop password: ','login'),('Confirm desktop password: ','login')]:
    wait(prompt,240);p.stdin.write((keys[key]+'\n').encode());p.stdin.flush();time.sleep(.2)
   wait('CLEANUP_RETRY_PASS' if mode=='retry' else 'CLEANUP_AMBIGUOUS_PRESERVED');p.wait(timeout=120);assert p.returncode==0
  s=text();assert 'CLEANUP_EXIT=0' in s and 'reboot: Power down' in s and all(v not in s for v in keys.values())
  retained={}
  for case in (['unlinkfail','syncfail'] if mode=='retry' else [mode]):
   final=D/(case+'.img');partial=D/(case+'.img.partial');st=final.stat()
   if case=='unlinkfail':
    ps=partial.stat();assert st.st_ino==ps.st_ino and st.st_dev==ps.st_dev and st.st_nlink==ps.st_nlink==2
   else:assert not partial.exists() and st.st_nlink==1
   header=D/(case+'.luks-header');assert header.stat().st_mode&0o777==0o600
   retained[case]={'image_sha256':sha(final),'header_sha256':sha(header),'link_count':st.st_nlink,'partial_exists':partial.exists()}
   if mode=='retry':assert retained[case]==json.loads((E/(a+'-'+case+'-runtime.json')).read_text())['retained'][case]
  if mode=='retry':assert 'M12_INSTALL_COMPLETE' in s and 'CLEANUP_INJECTED_' not in s
  else:
   marker,error=('CLEANUP_INJECTED_UNLINK_EACCES','published image exists; partial cleanup failed') if mode=='unlinkfail' else ('CLEANUP_INJECTED_FINAL_FSYNC_EIO','publication cleanup directory sync failed; inspect final path')
   assert marker in s and error in s and 'M12_INSTALL_COMPLETE' not in s and 'M12_INSTALL_PHASE state_finalized' in s
  (E/(a+'-'+mode+'-runtime.json')).write_text(json.dumps({'result':'verified','arch':a,'mode':mode,'command':cmd,'serial_sha256':sha(log),'controller_sha256':sha(Path(__file__)),'retained':retained,'secrets_not_logged':True,'clean_shutdown':True,'actual_power_cut':False,'ambiguous_originals_booted':False},indent=2)+'\n');print('CLEANUP_QEMU_PASS',a,mode,flush=True)
 finally:
  if p and p.poll() is None:
   if q:
    try:q.execute('quit');p.wait(timeout=15)
    except Exception:pass
   if p.poll() is None:p.terminate();p.wait(timeout=15)
  if q:q.close()
