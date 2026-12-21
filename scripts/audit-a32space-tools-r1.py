from pathlib import Path
import subprocess,hashlib,json
E=Path('evidence/a3.2-space-r1');rows={}
for a in ['arm64','amd64']:
 for name in ['zuno-provision','zuno-install']:
  p=Path('build/a32space-r1-'+a)/name;sdk=Path('/var/tmp/zuno-compiler.m4-'+a);binary='/out-a32space-r1/zuno-provision' if name=='zuno-provision' else '/src-a32space-r1/installer/target/release/zuno-install';s=subprocess.check_output(['chroot',str(sdk),'/usr/bin/readelf','-W','-h','-l','-d',binary],text=True)
  assert 'DYN (Position-Independent Executable file)' in s
  assert 'GNU_RELRO' in s and 'BIND_NOW' in s
  for l in s.splitlines():
   if 'GNU_STACK' in l:assert ' E ' not in l and 'RWE' not in l
   if l.strip().startswith('LOAD'):assert 'RWE' not in l
  rows[a+'-'+name]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'PIE_RELRO_NOW_NX':True,'readelf':s}
  sdk=Path('/var/tmp/zuno-compiler.m4-'+a);source=sdk/'src-a32space-r1'
  for n in ['installer/src/main.rs','installer/Cargo.toml','provisioning/main.cpp']:assert (source/n).read_bytes()==Path(n).read_bytes()
  assert p.read_bytes()==(sdk/('out-a32space-r1/zuno-provision' if name=='zuno-provision' else 'src-a32space-r1/installer/target/release/zuno-install')).read_bytes()
(E/'tool-audit.json').write_text(json.dumps({'result':'verified','tools':rows},indent=2)+'\n');print('A32_TOOLS_IDENTITY_ELF_PASS')
