from pathlib import Path
import subprocess,time,hashlib,json
E=Path('evidence/m14.1-final');X=Path('evidence/m14.1-r6')
while not (X/'amd64-runtime.exit').exists():time.sleep(5)
assert (X/'amd64-runtime.exit').read_text().strip()=='0'
for c in ['user','recovery','update','badboot','module-reload','signature-rejected']:
 for k in ['audit','grub-audit']:
  p=X/f'amd64-{c}-{k}.exit'
  while not p.exists():time.sleep(5)
  assert p.read_text().strip()=='0'
with (E/'readback.log').open('w') as f:subprocess.run(['python3','scripts/readback-m14-controlled.py'],stdout=f,stderr=subprocess.STDOUT,check=True)
old=Path('build/m14-r5-amd64');new=Path('build/m14-r6-amd64');rows={}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for name in ['root-v1.squashfs','installed.img','initrd.img','zuno-update','payload-image-hashes.json','bundles/v2.raucb','bundles/badboot.raucb',next(old.glob('*.deb')).name]:
 p=old/name;q=new/name;h=sha(p);assert sha(q)==h;rows[name]={'bytes':p.stat().st_size,'sha256':h};p.chmod(0o555 if p.stat().st_mode&0o111 else 0o444)
p=Path('build/m14-r5-stage-amd64/stage.img');q=Path('build/m14-r6-stage-amd64/stage.img');h=sha(p);assert sha(q)==h;rows['stage.img']={'bytes':p.stat().st_size,'sha256':h}
(E/'x86-input-transfer-final.json').write_text(json.dumps({'result':'verified','source':'m14-r5-amd64','candidate':'m14-r6-amd64','OS_package_update_bytes_unchanged':True,'controlled_IO_scope':'bulk verification/audits deferred until all VM workflows finish','files':rows},indent=2)+'\n')
print('M14_CONTROLLED_VERIFICATION_PASS')
