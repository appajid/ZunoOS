#!/usr/bin/env python3
from pathlib import Path
import subprocess,time
E=Path('evidence/m12-k734r2')
for a in ['arm64','amd64']:
 deadline=time.monotonic()+3600
 while not (E/f'{a}-installation.json').exists():assert time.monotonic()<deadline;time.sleep(2)
 d=Path(f'build/m12-k734r2-{a}');p=d/'header-recovery.img';assert not p.exists();subprocess.run(['cp','-c',str(d/'installed.img'),str(p)],check=True);p.chmod(0o600)
 (E/f'{a}-header-clone.ready').write_text('ready\n')
 print('M12_HEADER_CLONE_READY',a,flush=True)
