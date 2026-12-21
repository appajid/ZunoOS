from pathlib import Path
import time,subprocess
E=Path('evidence/m15.2-r1')
for a in ['arm64','amd64']:
 while not (E/f'{a}-cases-ready.exit').exists():time.sleep(3)
 assert (E/f'{a}-cases-ready.exit').read_text().strip()=='0'
 d=Path(f'build/m152-r1-{a}');p=d/'normal-plain-r2.img';assert not p.exists();subprocess.run(['cp','-c',str(d/'installed.img'),str(p)],check=True);p.chmod(0o600)
 (E/f'{a}-retry-cases-ready.exit').write_text('0\n')
