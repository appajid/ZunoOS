"""Read exact QEMU physical scanouts, including a qualified 2x logical desktop."""
from pathlib import Path
from PIL import Image
import hashlib
def png(source,dest,expected):
 with Image.open(source) as image:
  assert image.format=='PPM' and image.size==expected
  assert expected in [(1024,768),(1280,800),(2048,1536)]
  rgb=image.convert('RGB');pixels=rgb.tobytes();assert len(pixels)==expected[0]*expected[1]*3
  assert len(rgb.getcolors(expected[0]*expected[1]) or [])>4,'blank scanout'
  rgb.save(dest)
 return {'width':expected[0],'height':expected[1],'rgb_sha256':hashlib.sha256(pixels).hexdigest(),'png_sha256':hashlib.sha256(Path(dest).read_bytes()).hexdigest()}
