from pathlib import Path
import subprocess,json,hashlib
E=Path('evidence/a2.2-r7');rows=[]
for a in ['arm64','amd64']:
 src=Path(f'build/a22-r6-{a}');d=Path(f'build/a22-r7-{a}');d.mkdir(exist_ok=False)
 for old,new in [('installed.img','installed.img'),('initrd.img','initrd.img'),('observer-initrd.img','observer-initrd.img'),('keyboard.so','keyboard.so')]:
  p=src/old;q=d/new;subprocess.run(['cp','-c',str(p),str(q)],check=True);assert p.stat().st_ino!=q.stat().st_ino and p.stat().st_size==q.stat().st_size;q.chmod(0o600 if new=='installed.img' else 0o444);rows.append({'source':str(p.resolve()),'copy':str(q.resolve()),'bytes':q.stat().st_size,'method':'atomic APFS clone; A payload independently verified after assembly; masters retained'})
 (d/'desktop-shell.so').write_bytes(Path(f'build/a22-native-r11-{a}/desktop-shell.so').read_bytes());(d/'desktop-shell.so').chmod(0o444)
 (d/'tools').mkdir();(d/'bundles').mkdir()
 for p in (src/'tools').iterdir():
  q=d/'tools'/p.name;q.write_bytes(p.read_bytes());assert q.read_bytes()==p.read_bytes();q.chmod(0o555 if p.stat().st_mode&0o111 else 0o444)
(E/'input-copies.json').write_text(json.dumps(rows,indent=2)+'\n');print('A22_R3_INPUTS_COPIED')
