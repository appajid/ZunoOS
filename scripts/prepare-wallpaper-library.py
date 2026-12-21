#!/usr/bin/env python3
"""Prepare bounded, centre-cropped display assets; originals remain unchanged."""
from pathlib import Path
import hashlib,json,subprocess,tempfile,math,re
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'assets/wallpapers/library-sources.json').read_text())
out=root/'assets/wallpapers/library-v1';out.mkdir(exist_ok=True)
rows=[]
def run(args):return subprocess.check_output(args,text=True)
for item in manifest['images']:
 src=Path(manifest['source_directory'])/item['original']
 assert hashlib.sha256(src.read_bytes()).hexdigest()==item['sha256']
 info=run(['sips','-g','pixelWidth','-g','pixelHeight',str(src)])
 w=int(re.search(r'pixelWidth: (\d+)',info)[1]);h=int(re.search(r'pixelHeight: (\d+)',info)[1])
 scale=max(1280/w,720/h);nw=math.ceil(w*scale);nh=math.ceil(h*scale)
 with tempfile.TemporaryDirectory(prefix='zuno-wallpaper-') as td:
  temp=Path(td)/'scaled.png'
  run(['sips','-s','format','png','-z',str(nh),str(nw),str(src),'-o',str(temp)])
  dst=out/f"{item['id']}.jpg"
  run(['sips','-c','720','1280','-s','format','jpeg','-s','formatOptions','82',str(temp),'-o',str(dst)])
  thumb=out/f"{item['id']}-thumb.jpg"
  run(['sips','-z','90','160','-s','format','jpeg','-s','formatOptions','75',str(dst),'-o',str(thumb)])
 for p,dimensions in [(dst,[1280,720]),(thumb,[160,90])]:
  b=p.read_bytes();assert len(b)<=1024**2
  rows.append({'file':p.name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'dimensions':dimensions})
assert sum(r['bytes'] for r in rows)<=4*1024**2
(out/'manifest.json').write_text(json.dumps({'preparation':'macOS sips, centre cover, JPEG 82; thumbnails JPEG 75','originals':manifest['images'],'assets':rows,'total_bytes':sum(r['bytes'] for r in rows),'runtime_full_image_bytes':1280*720*4,'runtime_all_thumbnail_bytes':10*160*90*4},indent=2)+'\n')
print('Prepared',len(rows),'assets;',sum(r['bytes'] for r in rows),'bytes')
