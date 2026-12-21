from pathlib import Path
import json,hashlib
E=Path('evidence/a3.2-r2');out={}
for a in ['arm64','amd64']:
 r=json.loads((E/('artifact-verification-'+a+'.json')).read_text());assert r['result']=='verified' and r['partial_final_names_absent'] and r['late_snapshot_matches_retained_partial'];assert not set(out)&set(r['artifacts']);out.update(r['artifacts'])
 assert all(v['two_full_reads_equal'] for v in r['artifacts'].values())
(E/'artifact-verification.json').write_text(json.dumps({'result':'verified','artifacts':out,'partial_final_names_absent':True,'late_snapshot_matches_retained_partial':True},indent=2)+'\n')
paths=sorted(set(Path('scripts').glob('*a32*'))|set(Path('tests/a32').glob('*'))|{Path('installer/src/main.rs'),Path('installer/Cargo.toml'),Path('provisioning/main.cpp'),Path('provisioning/README.txt')})
(E/'source-identity.json').write_text(json.dumps({str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()},indent=2)+'\n');print('A32_EVIDENCE_COMBINED')
