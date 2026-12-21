from pathlib import Path
import os,json,hashlib,tarfile,io,re,subprocess,plistlib
R=Path.cwd();E=R/'evidence/a3.3.2-r1';cfg=json.loads((R/'config/storage.local.json').read_text());volume=Path(cfg['volume_mount']);info=plistlib.loads(subprocess.check_output(['/usr/sbin/diskutil','info','-plist',str(volume)]));assert info['VolumeUUID'].upper()==cfg['volume_uuid'].upper() and volume.is_mount()
accepted=json.loads((E/'verified-results.json').read_text());assert accepted['status']=='verified bounded A3.3.2 isolated trust qualification' and not accepted['A3_3_gate_closed'] and not accepted['Alpha_Beta_approved']
for p,h in json.loads((E/'final-consistency.json').read_text())['files'].items():assert hashlib.sha256((R/p).read_bytes()).hexdigest()==h
credential_values=[v.encode() for c in json.loads((R/'config/a24-credentials.local.json').read_text()).values() for v in c.values()]
D=Path(cfg['storage_root'])/'releases/A3.3.2';assert not D.exists();D.mkdir(parents=True)
private=re.compile(rb'(?m)^-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
class Hashed:
 def __init__(self,f):self.f=f;self.h=hashlib.sha256();self.name=f.name
 def write(self,b):n=self.f.write(b);assert n==len(b);self.h.update(b);return n
 def flush(self):return self.f.flush()
def archive(name,paths):
 target=D/name;partial=D/(name+'.partial');assert not partial.exists();members={}
 with partial.open('xb') as out:
  wrapper=Hashed(out)
  with tarfile.open(fileobj=wrapper,mode='w|gz',compresslevel=6) as tar:
   for p in paths:
    assert not p.is_symlink() and p.is_file() and not p.name.endswith('.luks-header');data=p.read_bytes();assert not private.search(data),str(p);assert not any(v in data for v in credential_values),'credential in archive input';relative=str(p.relative_to(R));assert not relative.startswith('/') and '..' not in Path(relative).parts
    st=p.stat();entry=tarfile.TarInfo(relative);entry.size=len(data);entry.mode=st.st_mode&0o777;entry.mtime=int(st.st_mtime);entry.uid=entry.gid=0;entry.uname=entry.gname='root';tar.addfile(entry,io.BytesIO(data));members[relative]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
  out.flush();os.fsync(out.fileno());written=wrapper.h.hexdigest()
 partial.rename(target);assert sha(target)==written
 with tarfile.open(target,'r:gz') as tar:
  entries=tar.getmembers();assert len(entries)==len(members) and {m.name for m in entries}==set(members)
  for m in entries:
   assert m.isfile();f=tar.extractfile(m);assert f is not None;data=f.read();assert len(data)==members[m.name]['bytes'] and hashlib.sha256(data).hexdigest()==members[m.name]['sha256']
 manifest={'result':'write-stream checksum, stored full read and every archived member verified','archive':name,'bytes':target.stat().st_size,'sha256':written,'members':members};dest=D/(name+'.manifest.json');dest.write_text(json.dumps(manifest,indent=2)+'\n');target.chmod(0o444);dest.chmod(0o444);print('A32_ARCHIVE_VERIFIED',name,len(members),flush=True);return {'path':str(target),'bytes':target.stat().st_size,'sha256':written,'manifest':str(dest),'manifest_sha256':sha(dest),'member_count':len(members),'all_members_read_back':True}
skip={'build','cache','evidence','.git','.agents','.codex','.aws','target','__pycache__','.pytest_cache','node_modules'};source=[]
for base,dirs,files in os.walk(R,topdown=True,followlinks=False):
 dirs[:]=sorted(d for d in dirs if d not in skip and not (Path(base)/d).is_symlink())
 for name in sorted(files):
  p=Path(base)/name
  if p.is_symlink() or name=='.DS_Store' or '.local.' in name or name.endswith(('.local','.pyc')):continue
  source.append(p)
evidence=[p for p in sorted(E.rglob('*')) if p.is_file() and not p.is_symlink() and p.name not in ['publication-verification.json','completion.log']]
public_fixtures=[]
for a in ['arm64','amd64']:
 for part in ['bundles','public-policy']:
  public_fixtures += [p for p in sorted((R/('build/a332-r1-'+a)/part).rglob('*')) if p.is_file() and not p.is_symlink()]
archives=[archive('ZunoOS_A3.3.2_Source.tar.gz',source),archive('ZunoOS_A3.3.2_Evidence.tar.gz',evidence),archive('ZunoOS_A3.3.2_Public_Test_Fixtures.tar.gz',public_fixtures)]
files={}
paths=[R/'docs/A3.3.2-results.txt']+[E/n for n in ['verified-results.json','public-fixture-inventory.json','image-identity.json','final-consistency.json','arm64-trust-matrix.json','amd64-trust-matrix.json','arm64-trust-state.json','amd64-trust-state.json','arm64-qa-root-r3.json','amd64-qa-root-r3.json']]
for p in paths:
 q=D/p.name;q.write_bytes(p.read_bytes());assert sha(q)==sha(p);q.chmod(0o444);files[q.name]={'sha256':sha(q),'bytes':q.stat().st_size}
q=D/'README.txt';q.write_text('ZunoOS A3.3.2 isolated trust qualification, not a consumer release.\nBoth ABIs:53 native preflight checks and67 QEMU checks each, including11 actual RAUC install refusals.\nPositive miniature payloads verified only, never installed. Slots/data/boot selection preserved.\nNo production keys or shipping trust changes. Private signing keys and QA credentials excluded.\nA3.3 integration/custody/rotation and Alpha/Beta remain open; physical ARM64 pending.\nSee A3.3.2-results.txt for exact scope and limits.\n');q.chmod(0o444);files[q.name]={'sha256':sha(q),'bytes':q.stat().st_size}
receipt={'result':'verified isolated trust qualification publication','date':'2026-11-22','destination':str(D),'accepted_results_sha256':sha(E/'verified-results.json'),'archives':archives,'files':files,'private_QA_credentials_absent':True,'private_PEM_header_scan_passed':True,'LUKS_header_backups_excluded':True,'A3_3_gate_closed':False,'Alpha_Beta_approved':False,'new_QEMU_runs':2,'healthy_boots':4,'QEMU_checks':134,'native_preflight_checks':106,'physical_ARM64':'pending','USB':'unchanged'}
p=D/'publication-verification.json';p.write_text(json.dumps(receipt,indent=2)+'\n');p.chmod(0o444);(E/'publication-verification.json').write_bytes(p.read_bytes());assert (E/'publication-verification.json').read_bytes()==p.read_bytes()
print('A332_QUALIFICATION_PUBLICATION_VERIFIED',str(D),flush=True)
