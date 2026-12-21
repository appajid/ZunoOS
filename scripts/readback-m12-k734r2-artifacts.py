#!/usr/bin/env python3
from pathlib import Path
import json,hashlib,subprocess
E=Path('evidence/m12-k734r2');rows=[]
for a in ['arm64','amd64']:
 D=Path(f'build/m12-k734r2-{a}');S=Path(f'build/m12-k734r2-stage-{a}')
 files=[D/'install-template.img',S/'stage.img',S/'vmlinuz',S/'initrd.img',Path(f'build/m12-bin-{a}/zuno-install')]+list((D/'bundles').glob('*.raucb'))
 files += [D/'root-v1.squashfs',D/'payload-image-hashes.json',D/'installer-live.qcow2',S/'packages-all.tsv',Path(f'build/kernel-7.3.4-{a}/zuno-kernel-qemu_7.3.4-1_{a}.deb'),Path(f'build/kernel-7.3.4-{a}/config'),Path(f'build/m12-rauc-{a}/rauc_1.13-3+deb13u1+zuno1_{a}.deb')]
 files += [D/(n+'.img') for n in ['installed','identity-repeat','user','wrong','recovery','update','badboot','unlock-interrupted','header-recovery','native-ab-control-r2','signature-rejected']]
 files += [D/(n+'.luks-header') for n in ['installed','identity-repeat']]
 for p in files:
  assert p.is_file() and not p.is_symlink(),str(p)
  h=hashlib.sha256()
  with p.open('rb') as f:
   while b:=f.read(4*1024*1024):h.update(b)
  mode=0o400 if p.suffix=='.luks-header' else 0o555 if p.stat().st_mode&0o111 else 0o444
  rows.append({'path':str(p.resolve()),'bytes':p.stat().st_size,'allocated_bytes':p.stat().st_blocks*512,'sha256':h.hexdigest(),'frozen_mode':oct(mode)});print('M12_READBACK',p,flush=True)
  if p.suffix!='.qcow2':p.chmod(mode)
 # Keep the installer-live overlay tied to its immutable, original backing path.
 p=D/'installer-live.qcow2';chain=json.loads(subprocess.check_output(['qemu-img','info','--output=json','--backing-chain',str(p)]));assert len(chain)==2 and chain[1]['filename']==str((S/'stage.img').resolve()) and chain[1]['format']=='raw';(E/f'{a}-installer-live-backing.json').write_text(json.dumps(chain,indent=2)+'\n');subprocess.run(['qemu-img','check',str(p)],check=True);p.chmod(0o444)
(E/'artifact-readback.json').write_text(json.dumps(rows,indent=2)+'\n');(E/'artifact-readback.exit').write_text('0\n');print('M12_ARTIFACT_READBACK_PASS',flush=True)
