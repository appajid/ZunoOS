from pathlib import Path
import json,hashlib
E=Path('evidence/a3.1-r2');m=json.loads((E/'amd64-recovery-manifest.json').read_text());p=Path('build/a31-r2-amd64/recovered.img');h=hashlib.sha256();left=m['payload_bytes']
with p.open('rb') as f:
 f.seek(m['payload_offset'])
 while left:b=f.read(min(left,1048576));assert b;h.update(b);left-=len(b)
assert h.hexdigest()==m['source_payload_sha256']
(E/'before-recovery-boot-payload-integrity.json').write_text(json.dumps({'result':'verified','image':str(p.resolve()),'payload_sha256':h.hexdigest(),'matches_original_accepted_ciphertext':True},indent=2)+'\n');print('A31_R2_X86_PAYLOAD_PASS')
