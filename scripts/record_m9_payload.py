from pathlib import Path
import hashlib,json,sys
out=Path(sys.argv[1]);version=sys.argv[2];image=out/f'root-{version}.squashfs'
with image.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
if version!='v1':assert h in (out/f'verified-{version}-info.txt').read_text()
p=out/'payload-image-hashes.json';r=json.loads(p.read_text()) if p.exists() else {};r[version]={'sha256':h,'bytes':image.stat().st_size};p.write_text(json.dumps(r,indent=2)+'\n')
if version!='v1':image.unlink()
