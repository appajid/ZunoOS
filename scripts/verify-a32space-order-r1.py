from pathlib import Path
import json,hashlib
E=Path('evidence/a3.2-space-r1');rows={}
for a in ['arm64','amd64']:
 p=E/(a+'-failure.serial.log');s=p.read_text();front=s.split('SPACE_LOWSPACE_FRONTEND',1)[1].split('SPACE_LOWSPACE_BACKEND',1)[0];back=s.split('SPACE_LOWSPACE_BACKEND',1)[1].split('SPACE_LOWSPACE_PASS',1)[0]
 assert 'Insufficient target filesystem space. No credentials requested.' in front
 assert 'M12_INSTALL_REFUSED insufficient target filesystem space' in back and 'credential descriptors' not in back
 assert 'Disk unlock:' not in front+back and 'SPACE_HASH_STARTED' not in front+back
 assert 'SPACE_KERNEL_WRITE_ENOSPC' in s
 rows[a]={'frontend_lowspace_before_prompt':True,'backend_exact_lowspace_reason_not_missing_descriptor':True,'source_hash_not_invoked_on_lowspace':True,'kernel_ENOSPC_observed':True,'serial_sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
(E/'lowspace-order-verification.json').write_text(json.dumps({'result':'verified','cases':rows},indent=2)+'\n');print('SPACE_PREFLIGHT_ORDER_VERIFIED')
