#!/usr/bin/env python3
from pathlib import Path
import tarfile,hashlib,json,zipfile,re
R=Path.cwd();out=Path('/Volumes/Macintosh HD2/ZunoOS/releases/M11');assert (Path('evidence/m11/verified-results.json')).is_file()
folders=['app-native','app-runtime','assets','auth','compatibility','compositor','config','controls','desktop-native','desktop-runtime','docs','graphics','hardware-native','native','platform','scripts','src','tests','updates','wifi-recovery','evidence/m11']
files=[Path(n) for n in ['AGENTS.md','README.md'] if Path(n).is_file()]
for d in folders:
 for p in Path(d).rglob('*'):
  if p.is_symlink() or not p.is_file():continue
  if any(x in p.parts for x in ['target','.git','__pycache__','.local','private']):continue
  if p.name.endswith(('.local.json','.key','.pem','.pyc')) or 'private-key' in p.name:continue
  b=p.read_bytes()
  assert not re.search(rb'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----',b),str(p)
  files.append(p)
manifest={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(files))}
archive=out/'ZunoOS_M11_Source_and_Verified_Evidence.tar.gz';assert not archive.exists()
with tarfile.open(archive,'w:gz') as t:
 for n in manifest:t.add(n,arcname='zunoos/'+n,recursive=False)
with tarfile.open(archive) as t:
 for n,h in manifest.items():assert hashlib.sha256(t.extractfile('zunoos/'+n).read()).hexdigest()==h
(out/'ZunoOS_M11_Verified_Report.txt').write_bytes(Path('docs/M11-results.txt').read_bytes())
(out/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
checks={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()}
(out/'SHA256SUMS.txt').write_text(''.join(h+'  '+n+'\n' for n,h in sorted(checks.items())))
Path('evidence/m11/publication-readback.json').write_text(json.dumps({'result':'archive members verified','files':len(manifest),'checksums':checks},indent=2)+'\n')
print('M11_PUBLICATION_READBACK_PASS',len(manifest))
