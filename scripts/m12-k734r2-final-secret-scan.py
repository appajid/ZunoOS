from pathlib import Path
import json,hashlib
E=Path('evidence/m12-k734r2')
assert (E/'signature-rejection-queue.exit').read_text().strip()=='0'
keys=[b'M12UserUnlockPassword',b'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef',b'M12LoginPassword42']
logs=list(E.glob('*.serial.log'));assert len(logs)>=20,len(logs)
rows={}
for p in logs:
 b=p.read_bytes();assert all(k not in b for k in keys),str(p)
 rows[str(p)]=hashlib.sha256(b).hexdigest()
(E/'secret-log-scan.json').write_text(json.dumps({'result':'no literal fixture credentials in runtime logs','files_sha256':rows},indent=2)+'\n')
print('M12_FINAL_RUNTIME_CREDENTIAL_SCAN_PASS')
