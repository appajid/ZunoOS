#!/usr/bin/env python3
import hashlib,json
from pathlib import Path
allowed=Path('/Volumes/Macintosh HD2/ZunoOS');files=[]
for a in ['arm64','amd64']:
 d=Path(f'build/m10.10-release-{a}');files+=[d/('rootfs.ext4' if a=='arm64' else 'zunoos-m8-thinkpad-bios.img')]
 if a=='arm64':files += [d/n for n in ['vmlinuz','initrd.img','evidence.vfat']]
 b=Path(f'build/m10.10-final-{a}');files += [b/n for n in ['zuno-settings','zuno-app-runtime','libzuno-accessibility.so','zuno-accessibility-broker','zuno-unlock','desktop-shell.so','zuno-atspi-registry.deb']]
 c=Path(f'build/m10-ab2-{a}' if a=='arm64' else 'build/m10-ab4-amd64');files+=[c/'zunoos-m9-ab.img',c/'root-v1.squashfs',c/'zuno-update']+[c/'bundles'/n for n in ['v2.raucb','badboot.raucb','badapp.raucb']]
rows=[]
for f in files:
 real=f.resolve();assert real.is_relative_to(allowed) and real.is_file() and not f.is_symlink(),str(f)
 h=hashlib.sha256()
 with real.open('rb') as r:
  while block:=r.read(4*1024*1024):h.update(block)
 if f.name=='zunoos-m9-ab.img':
  previous=f.parent/'base-image.sha256'
  if previous.exists():assert h.hexdigest()==previous.read_text().split()[0],'signed factory changed'
  else:
   assert 'm10-ab4-amd64' in str(f)
   previous.write_text(h.hexdigest()+'  '+str(f.resolve())+'\n')
 if f.suffix=='.raucb':
  records=[line.split() for line in (f.parent.parent/'payload-SHA256SUMS').read_text().splitlines()]
  expected=[row[0] for row in records if Path(row[-1]).name==f.name];assert expected==[h.hexdigest()],'signed bundle changed'
 if f.name in ['zuno-settings','libzuno-accessibility.so','zuno-accessibility-broker','zuno-unlock']:
  target='arm64' if '-arm64/' in str(f) else 'amd64';assert h.hexdigest()==json.loads(Path('evidence/m10-release/elf-layout.json').read_text())[target][f.name]['sha256']
 if f.name=='root-v1.squashfs':assert h.hexdigest()==json.loads((f.parent/'payload-image-hashes.json').read_text())['v1']['sha256'],'signed root changed'
 rows.append({'relative_path':str(f),'hd2_path':str(real),'bytes':real.stat().st_size,'sha256':h.hexdigest()});print('M110_READBACK_HASH',f,flush=True)
 # Freeze only original unbooted master images and signed payload artifacts.
 if f.name in ['rootfs.ext4','zunoos-m8-thinkpad-bios.img','zunoos-m9-ab.img','root-v1.squashfs'] or f.suffix=='.raucb':real.chmod(0o444)
Path('evidence/m10-release/final-artifacts.json').write_text(json.dumps({'scope':'fresh full-file SHA-256 readback of canonical unbooted masters, native binaries and signed native-only fixtures; not physical certification','artifacts':rows},indent=2)+'\n');print('M110_ARTIFACT_READBACK_PASS',len(rows),flush=True)
