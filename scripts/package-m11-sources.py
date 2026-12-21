#!/usr/bin/env python3
from pathlib import Path
import tarfile,hashlib,json
R=Path.cwd();out=Path('/Volumes/Macintosh HD2/ZunoOS/releases/M11');out.mkdir(parents=True,exist_ok=True)
items=[]
for folder in ['compatibility/wine-arm64']:
 items += [(p,str(p)) for p in Path(folder).rglob('*') if p.is_file() and not p.is_symlink()]
for p in Path('/Volumes/Macintosh HD2/ZunoOS/work/m11-wine-source').glob('wine_10.0*'):
 if p.is_file():items.append((p,'debian-source/'+p.name))
for n in ['reproduce-m11-wine-layout.sh','build-m11-wine-4k-package.sh','relink-m11-wine-4k.sh','build-m11-wine-debian-layout.sh']:
 p=Path('scripts')/n;items.append((p,str(p)))
for n in ['notepad-plus-plus-v8.9.9.1-source.tar.gz','notepad-source-tag.json']:
 p=Path('cache/m11')/n;items.append((p,'notepad-source/'+p.name))
manifest=[];archive=out/'ZunoOS_M11_Third_Party_Source.tar.gz';assert not archive.exists()
with tarfile.open(archive,'w:gz') as t:
 for p,n in items:
  assert p.is_file() and not p.is_symlink();t.add(p,arcname=n,recursive=False);manifest.append({'path':n,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
with tarfile.open(archive) as t:
 for row in manifest:assert hashlib.sha256(t.extractfile(row['path']).read()).hexdigest()==row['sha256']
Path('evidence/m11/third-party-source-archive.json').write_text(json.dumps({'archive':str(archive),'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'members':manifest},indent=2)+'\n')
print('THIRD_PARTY_SOURCE_ARCHIVE_READBACK_PASS',len(items))
