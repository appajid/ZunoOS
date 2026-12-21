from pathlib import Path
import sys,json,hashlib
E=Path('evidence/a3.2-abcut-r1');a=sys.argv[1];d=Path('build/a32abcut-r1-'+a);out={}
for c in ['cut','resume']:assert json.loads((E/(a+'-'+c+'-runtime.json')).read_text())['result']=='verified'
assert json.loads((E/(a+'-journal-audit.json')).read_text())['result']=='verified separate analysis clone journal replay'
for c in ['cut','resume','journal-view']:
 p=d/(c+'.img');p.chmod(0o444 if c=='resume' else 0o400)
 with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 out[c]={'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':h,'full_readback':True};print('ABCUT_FULL_READ',a,c,flush=True)
expected=json.loads((E/(a+'-cut-runtime.json')).read_text())['cut_image_sha256'];assert out['cut']['sha256']==expected
assert json.loads((E/(a+'-clone-identity.json')).read_text())['clone_sha256']==expected and json.loads((E/(a+'-journal-clone-identity.json')).read_text())['clone_sha256']==expected
assert out['journal-view']['sha256']!=expected
(E/(a+'-artifact-verification.json')).write_text(json.dumps({'result':'verified','images':out,'original_cut_unchanged':True,'original_never_booted':True,'replay_only_on_separate_clones':True},indent=2)+'\n')
