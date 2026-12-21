from pathlib import Path
import hashlib,json,stat
E=Path('evidence/a2.2-r10');rows={}
for a in ['arm64','amd64']:
 p=Path('build/a22-r8-'+a+'/installed.img');st=p.stat();assert stat.S_IMODE(st.st_mode)==0o444;expected=json.loads(Path('evidence/a2.2-r8',a+'-assembly.json').read_text());start=expected['root_offset'];end=start+expected['root_bytes'];whole=hashlib.sha256();root=hashlib.sha256();position=0
 with p.open('rb') as f:
  while block:=f.read(4*1024*1024):
   whole.update(block);left=max(start,position);right=min(end,position+len(block))
   if left<right:root.update(block[left-position:right-position])
   position+=len(block)
 assert position==st.st_size and root.hexdigest()==expected['root_sha256'];assert (p.stat().st_ino,p.stat().st_size,p.stat().st_mtime_ns)==(st.st_ino,st.st_size,st.st_mtime_ns)
 rows[a]={'path':str(p.resolve()),'bytes':st.st_size,'sha256':whole.hexdigest(),'root_sha256':root.hexdigest(),'root_bytes':expected['root_bytes'],'root_offset':start,'mode':0o444,'complete_read':True,'stable_during_read':True}
 (E/(a+'-master-artifact.json')).write_text(json.dumps(rows[a],indent=2)+'\n');print('A22_MASTER_FULL_READ_PASS',a,flush=True)
(E/'master-artifacts.json').write_text(json.dumps({'result':'verified','artifacts':rows},indent=2)+'\n')
