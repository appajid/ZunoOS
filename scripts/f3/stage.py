from pathlib import Path
import hashlib, json, os, shutil
os.umask(0o077)
root=Path('/Volumes/Seagate/ZunoOS-f3-r1')
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f3-r1')
if not root.parent.is_mount() or not reports.parents[2].is_mount():
    raise RuntimeError('Missing F3 storage')
ref=json.loads((reports.parent/'f1-r1/arm64/zstd-384-1/result.json').read_text())
for name,pin in ref['inputs'].items():
    if not name.startswith('payload/'): continue
    path=root.parent/'ZunoOS-f1-r1'/name
    if hashlib.sha256(path.read_bytes()).hexdigest()!=pin: raise ValueError(name)
    if not (root/name).exists(): shutil.copyfile(path,root/name)
for name in ('archive.sh','stress.sh','reserve.sh','sink.sh','check-sink.sh'):
    shutil.copyfile(Path(__file__).with_name(name),root/'payload'/name)
shutil.copyfile(root.parent/'ZunoOS-f2-r1/module/wineserver64',root/'payload/wineserver64')
