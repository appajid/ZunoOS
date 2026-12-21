#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,time
E=Path('evidence/m13-final');profiles={'arm64':'m13-r14','amd64':'m13-r16'};early={}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
def verify(p,rows):
 p=p.resolve();h=sha(p);assert h==sha(p);p.chmod(0o555 if p.name in ['agent.sh','m13-probe'] else 0o444);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};print('EARLY_READBACK',p,flush=True)
for a,profile in profiles.items():
 ep=Path('evidence')/profile;assert (ep/f'{a}-prepare.exit').read_text().strip()=='0';d=Path(f'build/{profile}-{a}');prepared={}
 for p in [d/'reliability.img',d/'m13-initrd.img',Path(f'build/{profile}-stage-{a}/stage.img')]:verify(p,prepared)
 (ep/'prepared-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':prepared},indent=2)+'\n');early.update(prepared)
 if a=='arm64':
  while not (ep/f'{a}-audit.exit').exists():time.sleep(2)
  assert (ep/f'{a}-audit.exit').read_text().strip()=='0'
  for p in sorted(d.rglob('*')):
   if p.is_file() and str(p.resolve()) not in early:verify(p,early)
 else:
  sleep_ep=Path('evidence')/(profile+'-sleep')
  while not (sleep_ep/f'{a}-runtime.exit').exists():time.sleep(2)
  assert (sleep_ep/f'{a}-runtime.exit').read_text().strip()=='0';verify(d/'sleep-diagnostic.img',early)
 for p in sorted(Path(f'build/m13-gpu-r2-{a}').iterdir()):
  if p.is_file():verify(p,early)
for p in sorted(Path('build/m13-lpc-r3-amd64').iterdir()):
 if p.is_file():verify(p,early)
(E/'early-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':early},indent=2)+'\n');print('M13_EARLY_READBACK_PASS',len(early))
