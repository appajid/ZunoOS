from pathlib import Path
import hashlib,json
E=Path('evidence/m14.9-r1');old=Path('evidence/m14.8-r1');pub=json.loads((old/'publication-verification.json').read_text());source=json.loads((Path(pub['path'])/'SOURCE_MANIFEST.json').read_text());record=old/'artifact-readback.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(record)==source[str(record)]['sha256'];rows=json.loads(record.read_text())['files'];checked={}
for a in ['arm64','amd64']:
 p=Path(f'build/m148-r1-{a}/payload-image-hashes.json');assert sha(p)==rows[str(p.resolve())]['sha256'];checked[str(p)]=sha(p)
 for c,oldcase in [('candidate','update'),('fallback','badboot')]:
  p=old/f'{a}-{oldcase}-state-audit.json';assert sha(p)==source[str(p)]['sha256'];checked[str(p)]=sha(p)
  b=json.loads((E/f'{a}-{c}-before-state.json').read_text());r=json.loads(p.read_text())
  for k in ['user_tree','machine_id','shadow_sha256']:assert b[k]==r[k]
(E/'reference-integrity-r2.json').write_text(json.dumps({'result':'verified','accepted_M14_8_reference_sha256':checked,'scope':'Original payload metadata and complete pre-runtime state references verified against accepted frozen manifests'},indent=2)+'\n');print('M149_REFERENCES_VERIFIED')
