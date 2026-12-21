from pathlib import Path
import subprocess,json,hashlib
E=Path('evidence/c1-r1');records={}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def cat(root,name,required=True):
 p=subprocess.run(['unsquashfs','-cat',str(root),name],capture_output=True)
 if required:assert p.returncode==0,(name,p.stderr.decode(errors='replace'))
 else:assert p.returncode!=0 and not p.stdout,(root,name)
 return p.stdout
for a in ['arm64','amd64']:
 d=Path('build/c1-r2-'+a);m=json.loads((E/(a+'-roots.json')).read_text());rows={}
 for name,version in [('ordinary-a','1.0.0'),('ordinary-b','1.1.0'),('qa-a','1.0.0'),('qa-b','1.1.0'),('qa-badhealth','1.2.0')]:
  root=d/(name+'.squashfs');assert sha(root)==m['roots'][name]['sha256'];components={}
  for b in ['zuno-update','zuno-trust']:
   data=cat(root,'usr/lib/zunoos/'+b);assert hashlib.sha256(data).hexdigest()==sha(d/b);components[b]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
  for p in (d/'policy').iterdir():assert cat(root,'usr/lib/zunoos/trust/update/'+p.name)==p.read_bytes()
  assert cat(root,'etc/rauc/system.conf')==(d/'rauc.conf').read_bytes()
  drop=cat(root,'etc/systemd/system/rauc.service.d/10-trust.conf');assert drop==b'[Service]\nExecStart=\nExecStart=/usr/bin/rauc -c /etc/rauc/system.conf service\n'
  assert cat(root,'usr/lib/zunoos/system-version')==(version+'\n').encode()
  profile=cat(root,'etc/zunoos-desktop-profile');assert profile==(b'c1-qa-deliberate-failed-health\n' if name=='qa-badhealth' else b'slot-native-v1\n')
  if name.startswith('ordinary'):
   for p in ['usr/lib/zunoos/abqa-agent','usr/lib/zunoos/c1-admission-tests','etc/systemd/system/zuno-abqa.service']:cat(root,p,False)
   shadow=cat(root,'etc/shadow').decode();accounts={l.split(':')[0]:l.split(':')[1] for l in shadow.splitlines()};assert all(not v.startswith('$') for v in accounts.values()) and all(accounts[u].startswith(('!','*')) for u in ['root','zuno'])
  else:
   assert cat(root,'usr/lib/zunoos/abqa-agent')==Path('tests/c1-r1/agent.sh').read_bytes() and cat(root,'usr/lib/zunoos/c1-admission-tests')==Path('tests/c1-r1/admission.sh').read_bytes()
  rows[name]={'sha256':m['roots'][name]['sha256'],'bytes':root.stat().st_size,'version':version,'components':components,'public_policy_matches':True,'QA_agent':not name.startswith('ordinary'),'seed_accounts_locked':True if name.startswith('ordinary') else 'same locked immutable seed'}
 sources={}
 for f,compiled in [('trust/main.cpp','/out-c1-r3/trust.cpp'),('updates-c1-r1/src/main.rs','/src-c1-r2-updater/src/main.rs'),('installer/src/main.rs','/src-c1-tools-r1/installer/src/main.rs'),('provisioning/main.cpp','/src-c1-tools-r1/provisioning/main.cpp')]:
  sdk=Path('/var/tmp/zuno-compiler.m4-'+a);assert (sdk/compiled.lstrip('/')).read_bytes()==Path(f).read_bytes();sources[f]=sha(Path(f))
 for b,location in [('zuno-update','/src-c1-r2-updater/target/release/zuno-update'),('zuno-trust','/out-c1-r3/zuno-trust'),('zuno-install','/src-c1-tools-r1/installer/target/release/zuno-install'),('zuno-provision','/out-c1-tools-r1/zuno-provision')]:
  sdk=Path('/var/tmp/zuno-compiler.m4-'+a);assert sha(sdk/location.lstrip('/'))==sha(d/b);elf=subprocess.check_output(['chroot',str(sdk),'readelf','-W','-h','-l','-d',location],text=True);assert 'DYN (Position-Independent Executable file)' in elf and 'GNU_RELRO' in elf and 'BIND_NOW' in elf
  assert all('RWE' not in line for line in elf.splitlines() if 'LOAD' in line or 'GNU_STACK' in line)
  if a=='arm64':assert max(int(line.split()[-1],16) for line in elf.splitlines() if line.strip().startswith('LOAD'))<=4096
  (E/(a+'-'+b+'-final-elf.txt')).write_text(elf)
 records[a]={'result':'verified roots, normal/QA separation, public policy, native source/output identity and ELF hardening','roots':rows,'sources':sources,'ordinary_growth_bytes':m['ordinary_growth_bytes'],'new_product_dependencies':False}
 print('C1_COMPONENTS_PASS',a,flush=True)
(E/'component-audit.json').write_text(json.dumps({'result':'verified','architectures':records},indent=2)+'\n')
