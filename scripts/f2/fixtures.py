"""Reproducible mixed data. Only generated test data enters the guest."""
from pathlib import Path
import hashlib, zipfile, json, os

os.umask(0o077)
root=Path('/Volumes/Seagate/ZunoOS-f2-r1')
report=Path('/Volumes/Macintosh HD2/ZunoOS/build/f2-r1')
if not root.parent.is_mount() or not report.parents[2].is_mount():
    raise RuntimeError('Both F2 drives required')
for size in (64,256):
    dest=root/'payload'/f'mixed{size}.zip'
    members={}
    with zipfile.ZipFile(dest,'x') as z:
        for i in range(size//4):
            name=f'block{i:03d}.bin'
            tag=f'F2-ZunoOS-{size}-{i:03d}'.encode()
            buf=hashlib.shake_256(tag).digest(3<<20)+(tag*80000)[:1<<20]
            assert len(buf)==4<<20
            members[name]=hashlib.sha256(buf).hexdigest()
            z.writestr(zipfile.ZipInfo(name),buf,compress_type=zipfile.ZIP_DEFLATED,compresslevel=1)
    with zipfile.ZipFile(dest) as z:
        assert z.namelist()==list(members)
        assert all(hashlib.sha256(z.read(n)).hexdigest()==v for n,v in members.items())
    with dest.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    data=dict(bytes=dest.stat().st_size,sha256=digest,members=members)
    (report/f'mixed{size}.json').write_text(json.dumps(data,indent=2)+'\n')
    (root/'payload'/f'mixed{size}.sha256').write_text(''.join(f'{v}  {n}\n' for n,v in members.items()))
    print(size,data['bytes'],digest,flush=True)
