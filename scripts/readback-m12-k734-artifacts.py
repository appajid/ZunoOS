#!/usr/bin/env python3
from pathlib import Path
import json,hashlib,subprocess
E=Path('evidence/m12-k734');rows=[]
for a in ['arm64','amd64']:
 D=Path(f'build/m12-k734-{a}');S=Path(f'build/m12-k734-stage-{a}')
 files=[D/'install-template.img',S/'stage.img',S/'vmlinuz',S/'initrd.img',Path(f'build/m12-bin-{a}/zuno-install')]+list((D/'bundles').glob('*.raucb'))
 files += [D/(n+'.img') for n in ['installed','identity-repeat','user','wrong','recovery','update','badboot','unlock-interrupted','header-recovery','native-ab-control']]
 files += [D/(n+'.luks-header') for n in ['installed','identity-repeat']]
 for p in files:
  assert p.is_file() and not p.is_symlink(),str(p)
  h=hashlib.sha256()
  with p.open('rb') as f:
   while b:=f.read(4*1024*1024):h.update(b)
  rows.append({'path':str(p.resolve()),'bytes':p.stat().st_size,'allocated_bytes':p.stat().st_blocks*512,'sha256':h.hexdigest()});print('M12_READBACK',p,flush=True)
  p.chmod(0o444 if p.suffix!='.luks-header' else 0o400)
 # Keep the installer-live overlay tied to its immutable, original backing path.
 p=D/'installer-live.qcow2';subprocess.run(['qemu-img','check',str(p)],check=True);p.chmod(0o444)
(E/'artifact-readback.json').write_text(json.dumps(rows,indent=2)+'\n');(E/'artifact-readback.exit').write_text('0\n');print('M12_ARTIFACT_READBACK_PASS',flush=True)
