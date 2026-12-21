from pathlib import Path
import hashlib,json
E=Path('evidence/a3.3.2-r1');out={}
for a in ['arm64','amd64']:
 d=Path('build/a332-r1-'+a);cases=json.loads((d/'bundles/cases.json').read_text())['cases'];assert len(cases)==50
 files={}
 for root in [d/'bundles',d/'public-policy']:
  for p in sorted(root.rglob('*')):
   if p.is_file():
    data=p.read_bytes();assert b'PRIVATE KEY' not in data;files[str(p.relative_to(d))]={'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
 out[a]={'fixture_count':len(cases),'expected_allow':sum(c['expected']==0 for c in cases),'expected_refuse':sum(c['expected']==2 for c in cases),'files':files,'private_keys_exported':False}
(E/'public-fixture-inventory.json').write_text(json.dumps(out,indent=2)+'\n')
print('A332_PUBLIC_INVENTORY_PASS')
