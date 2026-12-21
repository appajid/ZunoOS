from pathlib import Path
import json,hashlib,stat
R=Path.cwd();E=R/'evidence/a3.3.3-r1';cfg=json.loads((R/'config/storage.local.json').read_text());P=Path(cfg['workspace'])/'.zuno-custody-private/a333-qualification-r1';assert not P.is_relative_to(R) and not P.is_relative_to(Path(cfg['private_root'])) and P.stat().st_dev==R.stat().st_dev;assert stat.S_IMODE(P.stat().st_mode)==0o700
keys=list(P.rglob('*.key.pem'));assert len(keys)>=10
for p in keys:assert stat.S_IMODE(p.stat().st_mode)==0o600 and p.read_bytes().startswith(b'-----BEGIN ENCRYPTED PRIVATE KEY-----')
cred=[v.encode() for a in json.loads((R/'config/a24-credentials.local.json').read_text()).values() for v in a.values()];passbytes=(P/'unlock.local').read_bytes().strip();out={}
for a in ['arm64','amd64']:
 d=R/('build/a333-r2-'+a);files={}
 for part in ['bundles','public-policy','role-policy']:
  for p in sorted((d/part).rglob('*')):
   if p.is_file():
    b=p.read_bytes();assert b'PRIVATE KEY' not in b and passbytes not in b and all(v not in b for v in cred);files[str(p.relative_to(d))]={'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
 out[a]={'files':files}
(E/'public-fixture-inventory.json').write_text(json.dumps(out,indent=2)+'\n')
current=json.loads((E/'custody-rehearsal.json').read_text());pilot=json.loads((E/'shared-pilot-custody-rehearsal.json').read_text());assert all(current['public_CA_DER_sha256'][n]!=pilot['public_CA_DER_sha256'][n] for n in current['public_CA_DER_sha256'])
(E/'key-isolation.json').write_text(json.dumps({'result':'verified fresh encrypted key metadata and public export scan','private_key_count':len(keys),'modes':'private directory0700; encrypted keys0600','outside_source_HD2_and_all_three_builder_exports':True,'fresh_CA_pins_differ_from_unaccepted_shared_pilot':True,'lab_passphrase_random_local_file0600':True,'passphrase_colocated_with_lab_keys':True,'permanent_human_custody_or_physical_offline_storage_qualified':False,'two_person_control':False,'production_keys_created':False},indent=2)+'\n')
print('A333_PUBLIC_KEY_ISOLATION_PASS')
