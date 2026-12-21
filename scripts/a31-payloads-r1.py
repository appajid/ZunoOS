from pathlib import Path
import hashlib,json,sys
E=Path('evidence/a3.1-r1');phase=sys.argv[1];assert phase in ['before-recovery-boot','final']
def digest(p,offset,size):
 h=hashlib.sha256()
 with p.open('rb') as f:
  f.seek(offset)
  while size:b=f.read(min(size,1048576));assert b;h.update(b);size-=len(b)
 return h.hexdigest()
out={}
for a in ['arm64','amd64']:
 m=json.loads((E/(a+'-recovery-manifest.json')).read_text());D=Path('build/a31-r1-'+a)
 for case in ['wrong-keys','damaged','recovered']:
  p=(Path('build/a31-r2-amd64/recovered.img') if phase=='final' and a=='amd64' and case=='recovered' else D/(case+'.img'));st=p.stat();guard={'inode':st.st_ino,'bytes':st.st_size,'mtime_ns':st.st_mtime_ns,'mode':st.st_mode&511};row={'image':str(p.resolve()),'file_guard':guard}
  if phase=='before-recovery-boot':
   row['payload_sha256']=digest(p,m['payload_offset'],m['payload_bytes']);assert row['payload_sha256']==m['source_payload_sha256']
   if case=='damaged':assert digest(p,m['state_offset'],m['backup_bytes'])==hashlib.sha256(bytes(m['backup_bytes'])).hexdigest()
  else:
   if case!='recovered':
    old=json.loads((E/'before-recovery-boot-payload-integrity.json').read_text())['cases'][a+'-'+case];assert guard==old['file_guard'] and guard['mode']==0o444;row=dict(old,frozen_unchanged=True)
   assembly=json.loads(Path('evidence/a2.2-r8',a+'-assembly.json').read_text());row['root_A_sha256']=digest(p,assembly['root_offset'],assembly['root_bytes']);assert row['root_A_sha256']==assembly['root_sha256']
  out[a+'-'+case]=row
 assert digest(Path(m['backup']),0,m['backup_bytes'])==m['backup_sha256']
(E/(phase+'-payload-integrity.json')).write_text(json.dumps({'result':'verified','cases':out,'scope':'ciphertext unchanged immediately after restore; recovered ciphertext after normal boots not claimed identical'},indent=2)+'\n');print('A31_PAYLOAD_INTEGRITY_PASS',phase,flush=True)
