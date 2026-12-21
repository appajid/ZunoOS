"""Publish diagnostic A2.1 source/evidence; no OS release or private material."""
from pathlib import Path
import json,hashlib,tarfile,re,shutil
ROOT=Path(__file__).resolve().parents[1];E=ROOT/'evidence/a2.1-r4'
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 result=json.loads((E/'verified-results.json').read_text());assert result['status']=='A2.1 diagnostic native session-owner backend verified' and result['full_A2_complete'] is False and result['alpha_beta_production_approved'] is False
 for n,h in result['evidence_sha256'].items():assert digest(ROOT/n)==h,n
 out=Path('/Volumes/Macintosh HD2/ZunoOS/releases/A2.1');out.mkdir(exist_ok=False)
 manifest={};files=[]
 for p in sorted(ROOT.rglob('*')):
  rel=p.relative_to(ROOT)
  if p.is_symlink() or not p.is_file() or any(x in {'build','cache','.git','target','__pycache__'} for x in rel.parts):continue
  if p.name=='.DS_Store' or '.local.' in p.name:continue
  if rel.parts[0]=='evidence' and (len(rel.parts)<2 or not rel.parts[1].startswith('a2.1-')):continue
  b=p.read_bytes();assert not re.search(rb'-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----',b),rel
  manifest[str(rel)]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()};files.append((p,str(rel)))
 archive=out/'ZunoOS_A2_1_Source_and_Verified_Evidence.tar.gz'
 with tarfile.open(archive,'w:gz') as tf:
  for p,rel in files:tf.add(p,arcname=rel,recursive=False)
 seen=set()
 with tarfile.open(archive,'r:gz') as tf:
  for m in tf:
   assert m.isfile() and m.name in manifest
   b=tf.extractfile(m).read();assert len(b)==manifest[m.name]['bytes'] and hashlib.sha256(b).hexdigest()==manifest[m.name]['sha256'];seen.add(m.name)
 assert seen==set(manifest)
 (out/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
 for n in ['Release-Readiness-Checklist.txt','A2-plan.txt','A2.1-plan.txt','A2.1-session-contract.txt','A2.1-results.txt','A2.1-reproduction.txt']:shutil.copyfile(ROOT/'docs'/n,out/n)
 for n in ['verified-results.json','functional-audit.json','artifact-readback.json']:shutil.copyfile(E/n,out/n)
 for label,rel in [('A1','evidence/a1-r2/publication-verification.json'),('M15_2','evidence/m15.2-r1/publication-verification.json')]:
  shutil.copyfile(ROOT/rel,out/('INHERITED_'+label+'_PUBLICATION.json'))
 checks={}
 for p in sorted(out.iterdir()):
  if p.is_file():
   h=digest(p);assert digest(p)==h;checks[p.name]=h;p.chmod(0o444)
 p=out/'SHA256SUMS.txt';p.write_text(''.join(h+'  '+n+'\n' for n,h in checks.items()));h=digest(p);assert digest(p)==h;p.chmod(0o444);checks[p.name]=h
 (E/'publication-verification.json').write_text(json.dumps({'result':'verified','path':str(out),'archive_members_read_back':len(seen),'files':checks,'scope':'source/evidence checkpoint only; full A2 and Alpha/Beta pending'},indent=2)+'\n')
 (E/'finalization.exit').write_text('0\n');print('A21_PUBLICATION_VERIFIED',len(seen),flush=True)
if __name__=='__main__':main()
