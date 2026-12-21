#!/usr/bin/env python3
"""Publish only after full acceptance; read back every archive member."""
from pathlib import Path
import tarfile,hashlib,json,re,subprocess
R=Path.cwd();E=Path('evidence/m12-k734r2');r=json.loads((E/'verified-results.json').read_text());assert r['production_ready'] is False
out=Path('/Volumes/Macintosh HD2/ZunoOS/releases/M12');out.mkdir(exist_ok=False)
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  while b:=f.read(4*1024*1024):h.update(b)
 return h.hexdigest()
folders=['app-native','app-runtime','assets','auth','compatibility','compositor','config','controls','desktop-native','desktop-runtime','docs','graphics','hardware-native','installer','native','platform','scripts','src','tests','updates','wifi-recovery','evidence/m12','evidence/m12-k734','evidence/m12-k734r2']
files=[Path(n) for n in ['AGENTS.md','README.md'] if Path(n).is_file()]
for d in folders:
 for p in Path(d).rglob('*'):
  if p.is_symlink() or not p.is_file():continue
  if any(x in p.parts for x in ['target','.git','__pycache__','.local','private']):continue
  if p.name.endswith(('.local.json','.key','.pem','.pyc')) or 'private-key' in p.name:continue
  assert not re.search(rb'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----',p.read_bytes()),str(p)
  files.append(p)
manifest={str(p):sha(p) for p in sorted(set(files))}
archive=out/'ZunoOS_M12_Source_and_Verified_Evidence.tar.gz'
with tarfile.open(archive,'w:gz') as t:
 for n in manifest:t.add(n,arcname='zunoos/'+n,recursive=False)
with tarfile.open(archive) as t:
 assert len(t.getmembers())==len(manifest)
 for n,h in manifest.items():assert hashlib.sha256(t.extractfile('zunoos/'+n).read()).hexdigest()==h
(out/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
report=out/'ZunoOS_M12_Verified_Report.txt';report.write_bytes(Path('docs/M12-results.txt').read_bytes());assert sha(report)==sha('docs/M12-results.txt')
# Official corresponding source and exact public build inputs, without SDK keys.
kdir=out/'Linux-7.3.4-source';kdir.mkdir()
for n in ['linux-7.3.4.tar.xz','linux-7.3.4.tar.sign','gregkh-full.asc']:
 p=Path('cache/kernel-7.3.4')/n;subprocess.run(['cp','-c',str(p),str(kdir/n)],check=True);assert sha(p)==sha(kdir/n)
for a in ['arm64','amd64']:
 d=kdir/a;d.mkdir()
 for n in ['config','config-diff.txt','kernelrelease.txt','package.sha256',f'zuno-kernel-qemu_7.3.4-1_{a}.deb']:
  p=Path(f'build/kernel-7.3.4-{a}')/n;subprocess.run(['cp','-c',str(p),str(d/n)],check=True);assert sha(p)==sha(d/n)
 d=out/('RAUC-'+a);d.mkdir();p=Path(f'build/m12-rauc-{a}/rauc_1.13-3+deb13u1+zuno1_{a}.deb');subprocess.run(['cp','-c',str(p),str(d/p.name)],check=True);assert sha(p)==sha(d/p.name)
raucdir=out/'RAUC-corresponding-source';raucdir.mkdir()
for p in Path('/Volumes/Macintosh HD2/ZunoOS/work/m12-rauc-source').iterdir():
 if p.is_file():subprocess.run(['cp','-c',str(p),str(raucdir/p.name)],check=True);assert sha(p)==sha(raucdir/p.name)
for p in Path('updates/rauc-kernel-status').iterdir():
 if p.is_file():subprocess.run(['cp','-c',str(p),str(raucdir/p.name)],check=True);assert sha(p)==sha(raucdir/p.name)
checks={str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file()}
(out/'SHA256SUMS.txt').write_text(''.join(h+'  '+n+'\n' for n,h in sorted(checks.items())))
(E/'publication-readback.json').write_text(json.dumps({'result':'all archive members and publication artifacts verified','archive_members':len(manifest),'sha256':checks},indent=2)+'\n')
print('M12_PUBLICATION_READBACK_PASS',len(manifest))
