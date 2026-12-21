from pathlib import Path
import sys,json,hashlib
a,case=sys.argv[1:];assert a in ['arm64','amd64'] and case in ['normal','diagnostic-r3'];E=Path('evidence/a2.2-r10');image=Path('build/a22-r8-'+a)/(case+'.img');expected=json.loads(Path('evidence/a2.2-r8',a+'-assembly.json').read_text())
with image.open('rb') as f:
 f.seek(expected['root_offset']);left=expected['root_bytes'];h=hashlib.sha256()
 while left:b=f.read(min(left,1048576));assert b;h.update(b);left-=len(b)
assert h.hexdigest()==expected['root_sha256']
(E/(a+'-'+case+'-root-readback.json')).write_text(json.dumps({'result':'verified','image':str(image.resolve()),'root_offset':expected['root_offset'],'root_bytes':expected['root_bytes'],'root_sha256':h.hexdigest(),'product_root_matches_independent_audit':True},indent=2)+'\n');print('A22_CASE_ROOT_READBACK_PASS',a,case,flush=True)
