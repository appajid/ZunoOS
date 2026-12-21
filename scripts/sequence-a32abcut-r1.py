from pathlib import Path
import subprocess,time,json,sys,hashlib
arch=sys.argv[1];assert arch in ['arm64','amd64'];E=Path('evidence/a3.2-abcut-r1');D=Path('build/a32abcut-r1-'+arch);end=time.monotonic()+3600
while not (E/'native-probes.exit').exists():assert time.monotonic()<end;time.sleep(1)
assert (E/'native-probes.exit').read_text().strip()=='0';assert (E/(arch+'-prepared.exit')).read_text().strip()=='0'
subprocess.run([sys.executable,'scripts/run-a32abcut-r1.py',arch,'cut'],check=True)
p=D/'resume.img';assert not p.exists();subprocess.run(['cp','-c',str(D/'cut.img'),str(p)],check=True);p.chmod(0o600)
with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
expected=json.loads((E/(arch+'-cut-runtime.json')).read_text())['cut_image_sha256'];assert h==expected
(E/(arch+'-clone-identity.json')).write_text(json.dumps({'result':'verified exact cut clone before boot','cut_sha256':expected,'clone_sha256':h,'source_preserved_unbooted':True,'source':str((D/'cut.img').resolve()),'clone':str(p.resolve())},indent=2)+'\n')
subprocess.run([sys.executable,'scripts/run-a32abcut-r1.py',arch,'resume'],check=True)
print('ABCUT_SEQUENCE_PASS',arch,flush=True)
