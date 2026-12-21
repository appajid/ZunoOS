from pathlib import Path
import subprocess,json,hashlib,tempfile,shutil,os
E=Path('evidence/a2.4-r2')
for a in ['arm64','amd64']:
 d=Path('build/a24-r2-'+a);src=Path('build/m12-k734r2-'+a+'/install-template.img');stage=Path('build/m12-k734r2-stage-'+a+'/stage.img')
 assert (d/'install-template.img').is_file()
 # Fresh template keeps boot loader/layout; replaces all normal Root A bytes.
 assert (d/'install-template.img').stat().st_size==src.stat().st_size
 payload=Path('build/a22-r8-'+a+'/root-v1.squashfs');expected=json.loads(Path('evidence/a2.2-r8',a+'-assembly.json').read_text())
 with payload.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==expected['root_sha256']
 with (d/'install-template.img').open('r+b') as f:
  f.seek(194*1024**2)
  with payload.open('rb') as r:shutil.copyfileobj(r,f,1024**2)
  f.flush();os.fsync(f.fileno())
 # Template's plaintext seed may contain only locked account scaffolding,
 # never a login hash, installed identity or development user files.
 loop=subprocess.check_output(['losetup','--find','--show','--partscan',str(d/'install-template.img')],text=True).strip()
 with tempfile.TemporaryDirectory() as t:
  try:
   subprocess.run(['mount',loop+'p6',t],check=True);r=Path(t)
   for name in ['identity','zuno-user','zuno-app','user','inbox','qa-tools']:
    p=r/name
    if p.exists():shutil.rmtree(p)
   for name,uid,gid in [('zuno-user',996,988),('zuno-app',993,988),('user',0,0),('inbox',0,0)]:
    p=r/name;p.mkdir(mode=0o700);os.chown(p,uid,gid)
   shadow=(r/'initial-shadow').read_text();assert all(l.split(':')[1].startswith(('!','*')) for l in shadow.splitlines() if l.split(':')[0] in ['root','zuno'])
   assert 'identity' not in [p.name for p in r.iterdir()]
   (E/(a+'-seed.json')).write_text(json.dumps({'locked_root_and_single_desktop_account':True,'no_installed_identity':True,'user_and_app_directories_empty':True,'payload_sha256':expected['root_sha256']},indent=2)+'\n')
   subprocess.run(['sync','-f',t],check=True)
  finally:
   subprocess.run(['umount',t],check=True);subprocess.run(['losetup','-d',loop],check=True)
 with (d/'install-template.img').open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 (d/'base-image.sha256').write_text(h+'  '+str(d/'install-template.img')+'\n')
 # A disposable installer environment, not a normal desktop boot/root.
 assert (d/'stage.img').is_file() and (d/'stage.img').stat().st_size==stage.stat().st_size
 loop=subprocess.check_output(['losetup','--find','--show','--partscan',str(d/'stage.img')],text=True).strip();dev=loop+('p1' if a=='amd64' else '')
 with tempfile.TemporaryDirectory() as t:
  try:
   subprocess.run(['mount',dev,t],check=True);r=Path(t)
   for name in ['zuno-provision','zuno-install']:subprocess.run(['install','-m755',str(d/name),str(r/'usr/bin'/name)],check=True)
   subprocess.run(['install','-m755','tests/a24/install-init.sh',str(r/'usr/lib/zunoos/a24-install-init')],check=True)
   (r/'etc/a24-arch').write_text(a+'\n')
   for old_fixture in ['usr/lib/zunoos/m12-install-fixture','usr/lib/zunoos/m9-test-agent']:
    p=r/old_fixture
    if p.is_file():p.unlink()
   for name,srcname in [('vmlinuz','vmlinuz'),('initrd.img','initrd.img')]:shutil.copyfile(Path('build/m12-k734r2-stage-'+a)/srcname,d/name)
   subprocess.run(['sync','-f',t],check=True)
  finally:
   subprocess.run(['umount',t],check=True);subprocess.run(['losetup','-d',loop],check=True)
 print('A24_INPUTS_PREPARED',a,flush=True)
