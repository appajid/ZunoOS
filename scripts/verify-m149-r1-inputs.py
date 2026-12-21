from pathlib import Path
import hashlib,json
E=Path('evidence/m14.9-r1');old=Path('evidence/m14.8-r1');pub=json.loads((old/'publication-verification.json').read_text());manifest=Path(pub['path'])/'SOURCE_MANIFEST.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(manifest)==pub['files']['SOURCE_MANIFEST.json'];files=json.loads(manifest.read_text());rows={}
for n,r in files.items():
 if n.startswith(('hardware-native/','controls/','updates-m142-r4/','app-runtime/','compositor/','config/')):
  p=Path(n);assert sha(p)==r['sha256'],n;rows[n]=r['sha256']
assert len(rows)>20
refs={}
for n in ['verified-results.json','native-elf-audit.json','root-separation-audit.json','compiled-source-provenance.json']:
 p=old/n;assert sha(p)==files[str(p)]['sha256'];refs[str(p)]=sha(p)
assert json.loads((old/'verified-results.json').read_text())['status']=='M14.8 native System snapshots verified'
(E/'unchanged-production-inputs.json').write_text(json.dumps({'result':'verified','M14_8_source_manifest_sha256':sha(manifest),'files':rows,'inherited_proof_sha256':refs,'scope':'No product source or OS payload rebuild; prior native protections/QA separation are inherited only with exact slot payload identity'},indent=2)+'\n');print('M149_UNCHANGED_SOURCE_VERIFIED',len(rows))
