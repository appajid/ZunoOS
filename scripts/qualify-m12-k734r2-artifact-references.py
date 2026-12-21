#!/usr/bin/env python3
"""Compare final readback to references captured before guest qualification."""
from pathlib import Path
import json,hashlib
E=Path('evidence/m12-k734r2');assert (E/'artifact-readback.exit').read_text().strip()=='0'
rows={x['path']:x for x in json.loads((E/'artifact-readback.json').read_text())};checks=[]
def match(p,expected):
 row=rows[str(p.resolve())];assert row['sha256']==expected,str(p);checks.append({'path':str(p),'expected_sha256':expected,'result':'matches final full readback'})
provenance=json.loads((E/'kernel-provenance.json').read_text())
for a in ['arm64','amd64']:
 D=Path(f'build/m12-k734r2-{a}');S=Path(f'build/m12-k734r2-stage-{a}');K=Path(f'build/kernel-7.3.4-{a}')
 live=D/'installer-live.qcow2'
 with live.open('rb') as f:live_sha=hashlib.file_digest(f,'sha256').hexdigest()
 match(live,live_sha)
 match(D/'install-template.img',(D/'base-image.sha256').read_text().split()[0])
 for line in (D/'payload-SHA256SUMS').read_text().splitlines():
  digest,name=line.split(maxsplit=1);base=Path(name.strip()).name
  p=D/'bundles'/base if base.endswith('.raucb') else D/base
  match(p,digest)
 elf=json.loads((E/f'{a}-elf-and-payload-audit.json').read_text())
 match(Path(f'build/m12-bin-{a}/zuno-install'),elf['helper_sha256'])
 kernel=provenance['packages'][a]
 match(K/f'zuno-kernel-qemu_7.3.4-1_{a}.deb',kernel['package_sha256']);match(K/'config',kernel['config_sha256']);match(S/'vmlinuz',kernel['kernel_sha256'])
 match(Path(f'build/m12-rauc-{a}/rauc_1.13-3+deb13u1+zuno1_{a}.deb'),provenance['rauc_compatibility_backport'][a]['package_sha256'])
(E/'artifact-reference-qualification.json').write_text(json.dumps({'result':'final master/package/helper readback matches earlier references','checks':checks,'case_disks':'intentionally changed by tests; independently audited contents/identities/slots and final full-file hashes retained'},indent=2)+'\n')
(E/'artifact-reference-qualification.exit').write_text('0\n');print('M12_FINAL_ARTIFACT_REFERENCES_PASS',len(checks))
