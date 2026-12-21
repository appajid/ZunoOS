from pathlib import Path
import subprocess,tempfile,shutil,json,hashlib
E=Path('evidence/a2.4-r2');out={};fixtures=[b'M12UserUnlockPassword',b'M12LoginPassword42',b'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef']
for a in ['arm64','amd64']:
 payload=Path('build/a22-r8-'+a+'/root-v1.squashfs');expected=json.loads(Path('evidence/a2.2-r8',a+'-assembly.json').read_text())
 with tempfile.TemporaryDirectory() as t:
  subprocess.run(['mount','-t','tmpfs','-o','size=1700M','tmpfs',t],check=True)
  try:
   temp=Path(t);cached=temp/'input';shutil.copyfile(payload,cached)
   assert hashlib.sha256(cached.read_bytes()).hexdigest()==expected['root_sha256']
   root=temp/'root';subprocess.run(['unsquashfs','-no-progress','-d',str(root),str(cached)],check=True,stdout=subprocess.DEVNULL);cached.unlink()
   checked=0;found=[]
   for p in root.rglob('*'):
    if p.is_file() and not p.is_symlink():
     checked+=1
     if any(v in p.read_bytes() for v in fixtures):found.append(str(p.relative_to(root)))
   assert not found,found
   accounts={l.split(':')[0]:l.split(':')[1] for l in (root/'etc/shadow').read_text().splitlines()}
   assert all(accounts[n].startswith(('!','*')) for n in ['root','zuno'])
   assert not any(v.startswith('$') for v in accounts.values()),'unlocked password hash in immutable seed'
   out[a]={'result':'verified','root_sha256':expected['root_sha256'],'root_bytes':expected['root_bytes'],'regular_files_scanned':checked,'shared_fixture_password_strings_absent':True,'root_and_zuno_seed_locked':True}
  finally:subprocess.run(['umount',t],check=True)
(E/'product-root-audit.json').write_text(json.dumps(out,indent=2)+'\n');print('A24_PRODUCT_ROOT_NO_SHARED_SECRETS_PASS')
