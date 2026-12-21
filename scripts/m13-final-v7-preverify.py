from pathlib import Path
import hashlib,json,time
E=Path('evidence/m13-final');rows={}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
def verify(p):
 p=p.resolve();h=sha(p);assert h==sha(p);p.chmod(0o555 if p.name in ['agent.sh','m13-probe'] else 0o444);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};print('FINAL_INPUT_READBACK',p,flush=True)
for a in ['arm64','amd64']:
 while not Path(f'evidence/m13-r20/{a}-prepare.exit').exists():time.sleep(2)
 assert Path(f'evidence/m13-r20/{a}-prepare.exit').read_text().strip()=='0';d=Path(f'build/m13-r20-{a}')
 for p in [d/'reliability.img',d/'m13-initrd.img',Path(f'build/m13-r20-stage-{a}/stage.img')]:verify(p)
 for p in sorted(d.rglob('*')):
  if p.is_file() and p.name!='runtime.img' and str(p.resolve()) not in rows:verify(p)
 for p in sorted(Path(f'build/m13-gpu-r2-{a}').iterdir()):
  if p.is_file():verify(p)
for p in sorted(Path('build/m13-lpc-r3-amd64').iterdir()):
 if p.is_file():verify(p)
old=json.loads((E/'pre-log-budget/early-readback.json').read_text())
for n,v in old['files'].items():
 if n.endswith('/m13-r16-amd64/sleep-diagnostic.img'):
  p=Path(n);assert p.stat().st_size==v['bytes'] and p.stat().st_mode&0o222==0;rows[n]=v
(E/'prepared-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':rows},indent=2)+'\n')
while not Path('evidence/m13-r20/arm64-audit.exit').exists():time.sleep(2)
assert Path('evidence/m13-r20/arm64-audit.exit').read_text().strip()=='0';verify(Path('build/m13-r20-arm64/runtime.img'))
(E/'early-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':rows},indent=2)+'\n');print('M13_EARLY_READBACK_PASS',len(rows))
