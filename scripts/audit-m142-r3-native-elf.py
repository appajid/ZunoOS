from pathlib import Path
import subprocess,hashlib,json
rows={}
for a,profile in [('arm64','m142-r3'),('amd64','m142-r3')]:
 src=Path(f'build/m12-k734r2-{a}/root-v1.squashfs');dst=Path(f'build/{profile}-{a}/root-v1.squashfs');files={}
 listing=subprocess.check_output(['unsquashfs','-ls',str(src),'usr/lib/zunoos'],text=True)
 for line in listing.splitlines():
  if not line.startswith('squashfs-root/'):continue
  name=line.removeprefix('squashfs-root/')
  r=subprocess.run(['unsquashfs','-cat',str(src),name],capture_output=True)
  if r.returncode or r.stdout[:4]!=b'\x7fELF':continue
  actual=subprocess.check_output(['unsquashfs','-cat',str(dst),name]);
  if name=='usr/lib/zunoos/zuno-update':assert actual==Path(f'build/{profile}-{a}/zuno-update').read_bytes()
  else:assert actual==r.stdout,(a,name)
  files[name]={'bytes':len(actual),'sha256':hashlib.sha256(actual).hexdigest()}
 assert files and 'usr/lib/zunoos/zuno-shell' in files and 'usr/lib/zunoos/zuno-controls' in files
 rows[a]=files
Path('evidence/m14.2-r3/native-elf-audit.json').write_text(json.dumps({'result':'verified','scope':'all inherited project ELF files under usr/lib/zunoos match M12 except the versioned, source-built Rust updater','architectures':rows},indent=2)+'\n');print('M14_NATIVE_ELF_AUDIT_PASS',{a:len(v) for a,v in rows.items()})
