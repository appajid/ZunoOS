"""F2's exact 256 MiB of uncompressed content, now in a single ZIP entry."""
from pathlib import Path
import hashlib,json,os,zipfile
os.umask(0o077)
s=Path('/Volumes/Seagate/ZunoOS-f3-r1')
h=Path('/Volumes/Macintosh HD2/ZunoOS/build/f3-r1')
if not s.parent.is_mount() or not h.parents[2].is_mount(): raise RuntimeError('Storage missing')
original=s.parent/'ZunoOS-f2-r1/payload/mixed256.zip'
with original.open('rb') as f:
    if hashlib.file_digest(f,'sha256').hexdigest()!='6734b7259e1133cb6e127f4cc31c37ecc3703ec7077c20cd085ac05dd00e9e33':
        raise ValueError('Wrong F2 archive')
dest=s/'payload/single256.zip'
digest=hashlib.sha256()
name='single.bin'
with zipfile.ZipFile(original) as source, zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as output:
    with output.open(name,'w') as member:
        for i in range(64):
            buf=source.read(f'block{i:03d}.bin')
            digest.update(buf)
            member.write(buf)
with zipfile.ZipFile(dest) as archive:
    if archive.namelist()!=[name] or archive.getinfo(name).file_size!=256<<20: raise ValueError('layout')
    with archive.open(name) as f:
        if hashlib.file_digest(f,'sha256').digest()!=digest.digest(): raise ValueError('member')
with dest.open('rb') as f: zip_hash=hashlib.file_digest(f,'sha256').hexdigest()
meta=dict(bytes=dest.stat().st_size,sha256=zip_hash,members={name:digest.hexdigest()})
(h/'single256.json').write_text(json.dumps(meta,indent=2)+'\n')
(s/'payload/single256.sha256').write_text(digest.hexdigest()+'  '+name+'\n')
print(meta)
