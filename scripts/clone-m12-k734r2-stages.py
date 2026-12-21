from pathlib import Path
import subprocess,time
for a in ['arm64','amd64']:
 p=Path(f'evidence/m12-k734/{a}-finish-m12-k734-live.exit')
 while not p.exists():time.sleep(2)
 assert p.read_text().strip()=='0'
 old=Path(f'build/m12-k734-stage-{a}');new=Path(f'build/m12-k734r2-stage-{a}')
 new.mkdir(exist_ok=False)
 for n in ['stage.img','initial-state.tar','initial-shadow','initial-passwd']:
  subprocess.run(['cp','-c',str(old/n),str(new/n)],check=True)
 (new/'stage.img').chmod(0o600)
 d=Path(f'build/m12-k734r2-{a}');d.mkdir(exist_ok=False)
 subprocess.run(['cp','-c',f'build/m12-k734-{a}/zuno-update',str(d/'zuno-update')],check=True)
 (new/'stage-clone.ready').write_text('cloned unmodified pilot stage; new identity\n')
 print('M12_R2_STAGE_CLONE',a,flush=True)
