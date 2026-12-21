from pathlib import Path
import subprocess,tempfile,time,json,sys,hashlib
arch=sys.argv[1];assert arch in ['arm64','amd64'];arm=arch=='arm64';E=Path('evidence/a2.4-r1');D=Path('build/a24-r1-'+arch).resolve();log=E/(arch+'-install.serial.log');assert not log.exists()
secrets=json.loads(Path('config/a24-credentials.local.json').read_text())[arch]
cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-nographic','-monitor','none','-nic','none','-no-reboot','-drive',f'file={D}/stage.img,format=raw,if=virtio,cache=writeback','-kernel',str(D/'vmlinuz'),'-initrd',str(D/'initrd.img'),'-append',f'root=/dev/vda{1 if not arm else ""} rw rootfstype=ext4 console={"ttyAMA0" if arm else "ttyS0"} init=/usr/lib/zunoos/a24-install-init loglevel=4','-virtfs','local,path=/Volumes/Macintosh HD2/ZunoOS,mount_tag=m12storage,security_model=none','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
p=None
try:
 with log.open('xb') as out:
  p=subprocess.Popen(cmd,stdout=out,stderr=out,stdin=subprocess.PIPE)
  def text():return log.read_text(errors='replace')
  def wait(s,count=1,seconds=240):
   end=time.monotonic()+seconds
   while text().count(s)<count:assert p.poll() is None and time.monotonic()<end,s;time.sleep(.1)
  def enter(prompt,value):
   n=text().count(prompt);wait(prompt,max(1,n));p.stdin.write((value+'\n').encode());p.stdin.flush();time.sleep(.1)
  wait('A24_CASE=mismatch');wait('Disk unlock: ');p.stdin.write(b'FirstMismatchPass42\n');p.stdin.flush();wait('Confirm disk unlock: ');p.stdin.write(b'OtherMismatchPass42\n');p.stdin.flush();wait('A24_GUARD_PASS=mismatch')
  wait('A24_CASE=short');wait('Disk unlock: ',2);p.stdin.write(b'short\n');p.stdin.flush();wait('A24_GUARD_PASS=short')
  wait('A24_CASE=reuse');wait('Disk unlock: ',3)
  for prompt in ['Disk unlock: ','Confirm disk unlock: ','Recovery: ','Confirm recovery: ','Desktop password: ','Confirm desktop password: ']:
   if prompt!='Disk unlock: ':wait(prompt,2 if prompt=='Confirm disk unlock: ' else 1)
   p.stdin.write(b'ReusedCredential42\n');p.stdin.flush();time.sleep(.2)
  wait('A24_GUARD_PASS=reuse');wait('A24_CASE=eof');wait('Disk unlock: ',4);p.stdin.write(b'\x04');p.stdin.flush();wait('A24_GUARD_PASS=eof')
  wait('A24_CASE=install');wait('Disk unlock: ',5)
  for i,prompt in enumerate(['Disk unlock: ','Confirm disk unlock: ','Recovery: ','Confirm recovery: ','Desktop password: ','Confirm desktop password: ']):
   if i:wait(prompt,3 if i==1 else 2)
   key=['disk','disk','recovery','recovery','login','login'][i];p.stdin.write((secrets[key]+'\n').encode());p.stdin.flush();time.sleep(.2)
  wait('A24_FRESH_INSTALL_PASS',seconds=2400);p.wait(timeout=120);assert p.returncode==0
 s=text();assert 'A24_INSTALL_EXIT=0' in s and 'reboot: Power down' in s
 for k in ['mismatch','short','reuse','eof','nontty','existing']:assert 'A24_GUARD_PASS='+k in s
 assert 'A24_TERMINAL_RESTORED' in s
 for value in list(secrets.values())+['FirstMismatchPass42','OtherMismatchPass42','ReusedCredential42']:assert value not in s,'credential echoed into serial log'
 (E/(arch+'-installation.json')).write_text(json.dumps({'result':'verified','arch':arch,'hidden_terminal_setup':True,'six_guard_cases':True,'secrets_absent_from_serial':True,'command':cmd,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest()},indent=2)+'\n');print('A24_INSTALL_PASS',arch,flush=True)
finally:
 if p and p.poll() is None:p.terminate();p.wait(timeout=15)
