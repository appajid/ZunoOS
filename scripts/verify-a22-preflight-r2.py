from pathlib import Path
import hashlib,json
E=Path('evidence/a2.2-r4')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert json.loads((E/'compiler-shutdown-pre-runtime.json').read_text())['root_readonly']
assert 'No errors' in (E/'compiler-container-check-pre-runtime.txt').read_text()
result={'result':'verified','scope':'A2.2 installed A-slot native integration; physical ARM64 pending','controller_sha256':sha(Path('scripts/run-a22-r4.py')),'profiles':{},'sources':{}}
assert Path('scripts/run-a22-r4.py').read_bytes()==(E/'frozen-runtime-controller-r4.py').read_bytes()
for a in ['arm64','amd64']:
 d=Path(f'build/a22-r4-{a}');b=Path(f'build/a22-native-r9-{a}');r=json.loads((E/(a+'-root-audit.json')).read_text());assert r['result']=='verified' and r['root_sha256']==sha(d/'root-v1.squashfs')
 for src,dest in [('hardware-native','hardware-native'),('auth/session','session'),('controls','controls'),('desktop-runtime','desktop-runtime')]:
  for p in Path(src).rglob('*'):
   if p.is_file() and 'target' not in p.relative_to(src).parts:
    frozen=E/('frozen-sdk-'+a)/'r9'/dest/p.relative_to(src);assert p.read_bytes()==frozen.read_bytes(),(a,str(p));result['sources'][str(p)]=sha(p)
 profiles={}
 for p in b.iterdir():
  data=p.read_bytes();assert data[:4]==b'\x7fELF' and int.from_bytes(data[18:20],'little')==(183 if a=='arm64' else 62)
  if p.name.startswith('session-'):assert p.stat().st_size<=65536
  profiles[p.name]={'bytes':p.stat().st_size,'sha256':sha(p)}
 assert (d/'observer-initrd.img').read_bytes().startswith((d/'initrd.img').read_bytes())
 for n in ['agent.sh','probe']:
  assert n+'\n' in (d/'tools/SHA256SUMS').read_text()
 assert (d/'tools/agent.sh').read_bytes()==Path('tests/a22/agent-v4.sh').read_bytes()
 result['profiles'][a]={'root_sha256':r['root_sha256'],'root_bytes':(d/'root-v1.squashfs').stat().st_size,'root_growth':(d/'root-v1.squashfs').stat().st_size-Path(f'build/m152-r1-{a}/root-v1.squashfs').stat().st_size,'ELF':profiles,'original_initrd_sha256':sha(d/'initrd.img'),'observer_initrd_sha256':sha(d/'observer-initrd.img'),'test_agent_sha256':sha(d/'tools/agent.sh')}
 assert result['profiles'][a]['root_growth']<=2*1024**2
(E/'runtime-ready-r9.json').write_text(json.dumps(result,indent=2)+'\n');print('A22_RUNTIME_PREFLIGHT_PASS',flush=True)
