"""Stage only pinned runtime files and the F4 job in the disposable payload."""
from pathlib import Path
import hashlib, json, os, shutil
os.umask(0o077)
s=Path('/Volumes/Seagate')
h=Path('/Volumes/Macintosh HD2')
if not all(x.is_mount() for x in (s,h)):
    raise RuntimeError('Missing volumes')
root=s/'ZunoOS-f4-r1'
reports=h/'ZunoOS/build/f4-r1'
prior=reports.parent/'f3-r1'
for folder in (root/'payload',root/'arm64',reports/'arm64'):
    folder.mkdir(parents=True,exist_ok=True)
pins=json.loads((prior/'arm64/auto-3/result.json').read_text())['inputs']
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()
for key,pin in pins.items():
    if not key.startswith('payload/') or Path(key).name in ('archive.sh','stress.sh','check-sink.sh'):
        continue
    src=s/'ZunoOS-f3-r1'/key
    target=root/key
    if not target.exists():
        if digest(src)!=pin: raise ValueError(key)
        shutil.copyfile(src,target)
    if target.is_symlink() or digest(target)!=pin: raise ValueError(key)
for name in ('archive.sh','stress.sh','extract.sh'):
    shutil.copyfile(Path(__file__).with_name(name),root/'payload'/name)
if not (reports/'single256.json').exists():
    shutil.copyfile(prior/'single256.json',reports/'single256.json')
