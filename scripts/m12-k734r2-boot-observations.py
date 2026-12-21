#!/usr/bin/env python3
from pathlib import Path
import json,re,hashlib
E=Path('evidence/m12-k734r2')
for a in ['arm64','amd64']:
 p=E/f'{a}-user.serial.log';s=p.read_text(errors='replace')
 def event(name):
  m=re.search(r'ZUNO_M8 '+name+r' mono=([0-9.]+)',s);assert m,name;return float(m[1])
 r={'arch':a,'kernel_monotonic_to_desktop_ready_seconds':event('DESKTOP_READY'),'kernel_monotonic_to_first_frame_callback_seconds':event('FRAME'),'unlock_prompt_count':s.count('Enter passphrase for '),'kernel':'7.3.4-zuno-m12','serial_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'scope':'Single normal firmware boot in QEMU with automatically supplied synthetic key. Kernel-monotonic observations include simulated unlock delay; exclude firmware elapsed time. ARM HVF and x64 TCG on external HD2. Not a physical cold-boot benchmark or isolated kernel speed comparison.'}
 assert r['unlock_prompt_count']==1
 (E/f'{a}-boot-observation.json').write_text(json.dumps(r,indent=2)+'\n')
 print(json.dumps(r,indent=2))
