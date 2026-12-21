from pathlib import Path
import subprocess,tempfile,time,json,sys,hashlib
from test_graphics import QMP
arch,mode=sys.argv[1:];assert arch in ['arm64','amd64'] and mode in ['cut','retry'];arm=arch=='arm64';E=Path('evidence/a3.2-r2');D=Path('build/a32-r2-'+arch).resolve();log=E/(arch+'-'+mode+'.serial.log');assert not log.exists();secrets=json.loads(Path('config/a24-credentials.local.json').read_text())[arch]
with tempfile.TemporaryDirectory(prefix='zuno-a32-') as td:
 t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-nographic','-monitor','none','-nic','none','-no-reboot','-qmp',f'unix:{t}/qmp,server=on,wait=off','-drive',f'file={D}/{mode}-stage.img,format=raw,if=virtio,cache=writeback','-kernel',str(D/'vmlinuz'),'-initrd',str(D/'initrd.img'),'-append',f'root=/dev/vda{1 if not arm else ""} rw rootfstype=ext4 console={"ttyAMA0" if arm else "ttyS0"} init=/usr/lib/zunoos/a32-install-init loglevel=4','-virtfs','local,path=/Volumes/Macintosh HD2/ZunoOS,mount_tag=m12storage,security_model=none','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 p=q=None
 def text():return log.read_text(errors='replace')
 def wait(s,seconds=2400):
  end=time.monotonic()+seconds
  while s not in text():assert p.poll() is None and time.monotonic()<end,s;time.sleep(.1)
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
   wait('A32_MODE='+mode,240)
   if mode=='retry':wait('A32_REUSE_REFUSED_STAT_UNCHANGED')
   prompts=['Disk unlock: ','Confirm disk unlock: ','Recovery: ','Confirm recovery: ','Desktop password: ','Confirm desktop password: ']
   for i,prompt in enumerate(prompts):
    wait(prompt,240);p.stdin.write((secrets[['disk','disk','recovery','recovery','login','login'][i]]+'\n').encode());p.stdin.flush();time.sleep(.2)
   snapshots=[]
   if mode=='cut':
    for checkpoint in ['before-format','before-recovery-key','before-publication']:
     wait('A32_CHECKPOINT='+checkpoint);assert (D/('checkpoint-'+checkpoint+'.ready')).exists()
     q.execute('stop');assert q.execute('query-status')['status']=='paused'
     assert not (D/'interrupted.img').exists() and (D/'interrupted.img.partial').exists()
     dst=D/('snapshot-'+checkpoint+'.partial');assert not dst.exists();subprocess.run(['cp','-c',str(D/'interrupted.img.partial'),str(dst)],check=True);dst.chmod(0o400)
     snapshots.append({'checkpoint':checkpoint,'snapshot':str(dst),'bytes':dst.stat().st_size,'final_name_absent':True,'method':'VM paused at QA external-tool boundary; APFS copy'})
     if checkpoint=='before-publication':q.execute('quit');p.wait(timeout=30)
     else:(D/('continue-'+checkpoint)).touch();q.execute('cont')
    assert p.returncode==0 and 'M12_INSTALL_COMPLETE' not in text() and 'A32_UNEXPECTED_CUT_COMPLETED' not in text();assert not (D/'interrupted.img').exists()
   else:
    wait('A32_PUBLISHED_INSTALL_PASS');p.wait(timeout=120);assert p.returncode==0 and 'reboot: Power down' in text()
  assert all(v not in text() for v in secrets.values())
  with (D/'interrupted.img.partial').open('rb') as f:partial_sha=hashlib.file_digest(f,'sha256').hexdigest()
  if mode=='retry':assert partial_sha==json.loads((E/(arch+'-cut-runtime.json')).read_text())['retained_partial_sha256']
  (E/(arch+'-'+mode+'-runtime.json')).write_text(json.dumps({'result':'verified','arch':arch,'mode':mode,'command':cmd,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'controller_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'snapshots':snapshots,'retained_partial_sha256':partial_sha,'actual_VM_power_cut':mode=='cut','cut_scope':'late boundary only; first two checkpoints are paused snapshots'},indent=2)+'\n');print('A32_INSTALL_QEMU_PASS',arch,mode,flush=True)
 finally:
  if p and p.poll() is None:
   if q:
    try:q.execute('quit');p.wait(timeout=10)
    except Exception:pass
   if p.poll() is None:p.terminate();p.wait(timeout=15)
  if q:q.close()
