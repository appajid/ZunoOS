from pathlib import Path
import hashlib,json,time
E=Path('evidence/m14.3-r3');rows={}
while not (E/'all-audits.exit').exists():time.sleep(5)
assert (E/'all-audits.exit').read_text().strip()=='0'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(p):
 h=sha(p);assert sha(p)==h;p.chmod(0o555 if p.stat().st_mode&0o111 else 0o444)
 rows[str(p.resolve())]={'bytes':p.stat().st_size,'sha256':h}
 (E/'readback-progress.json').write_text(json.dumps({'result':'in progress','files':rows},indent=2)+'\n');print('M142_READBACK',p,flush=True)
for a in ['arm64','amd64']:
 d=Path(f'build/m143-r3-{a}')
 for p in sorted(d.iterdir()):
  if p.is_file():check(p)
 for sub in ['bundles','bundles-badsig','bundles-badboot-as-v2']:
  for p in sorted((d/sub).iterdir()):
   if p.is_file():check(p)
 check(Path(f'build/m143-r3-stage-{a}/stage.img'))
for p in sorted(Path('build/m143-r3-common').rglob('*')):
 if p.is_file():check(p)
(E/'artifact-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':rows},indent=2)+'\n');print('M142_READBACK_PASS',len(rows),flush=True)

transfers={}
for a in ['arm64','amd64']:
 old=Path(f'build/m143-r2-{a}');new=Path(f'build/m143-r3-{a}')
 for p in sorted(old.iterdir()):
  if not p.is_file() or p.name=='user.img':continue
  q=new/p.name;h=sha(p);assert rows[str(q.resolve())]['sha256']==h;transfers[a+'/'+p.name]={'bytes':p.stat().st_size,'sha256':h}
 for p in sorted((old/'bundles').iterdir()):
  q=new/'bundles'/p.name;h=sha(p);assert rows[str(q.resolve())]['sha256']==h;transfers[a+'/bundles/'+p.name]={'bytes':p.stat().st_size,'sha256':h}
 p=Path(f'build/m143-r2-stage-{a}/stage.img');q=Path(f'build/m143-r3-stage-{a}/stage.img');h=sha(p);assert rows[str(q.resolve())]['sha256']==h;transfers[a+'/stage.img']={'bytes':p.stat().st_size,'sha256':h}
(E/'input-transfer.json').write_text(json.dumps({'result':'verified','source_build':'m143-r2','controller_retry':'m143-r3','OS_bytes_unchanged':True,'files':transfers},indent=2)+'\n')
print('M143_TRANSFER_PASS',flush=True)
