from pathlib import Path
import subprocess,json,time,sys
arch=sys.argv[1];assert arch in ['arm64','amd64'];p=Path('evidence/a3.2-statecut-r1')/(arch+'-cut-runtime.json');end=time.monotonic()+2400
while True:
 try:
  if json.loads(p.read_text())['result']=='verified':break
 except (OSError,ValueError):pass
 assert time.monotonic()<end;time.sleep(1)
d=Path('build/a32state-r1-'+arch);dst=d/'state-replay.img';assert not dst.exists();subprocess.run(['cp','-c',str(d/'interrupted.img.partial'),str(dst)],check=True);dst.chmod(0o600);print('STATE_ANALYSIS_CLONE_READY',arch,flush=True)
