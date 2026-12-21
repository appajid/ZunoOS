from pathlib import Path
import hashlib,json
E=Path('evidence/m13-r4');assert (E/'amd64-audit.exit').read_text().strip()=='0';D=Path('build/m13-r4-amd64').resolve();rows={}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
for p in sorted(D.rglob('*')):
 if p.is_file():
  h=sha(p);assert h==sha(p);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};p.chmod(0o555 if p.parent.name=='tools' else 0o444)
Path('evidence/m13-r3/supplemental-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':rows},indent=2)+'\n');print('SUPPLEMENT_READBACK_PASS')
