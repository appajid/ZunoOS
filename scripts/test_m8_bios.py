#!/usr/bin/env python3
"""Experimental BIOS/GUI preflight only. Never certifies physical hardware."""
import argparse,hashlib,json,re,struct,subprocess,tempfile,time,zlib
from pathlib import Path
from test_graphics import QMP,REPO
from test_desktop import chord

def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def png(ppm,target,expected):
 b=ppm.read_bytes();m=re.match(rb'P6\s+(\d+)\s+(\d+)\s+255\n',b)
 if not m:raise ValueError('PPM header')
 w,h=map(int,m.groups());pixels=b[m.end():]
 # QEMU pads PPM scanlines to a four-byte stride at widths such as 1366.
 stride=(w*3+3)&~3
 if stride!=w*3 and len(pixels)==stride*h:
  pixels=b''.join(pixels[y*stride:y*stride+w*3] for y in range(h))
 if (w,h)!=expected or not 640<=w<=1920 or not 600<=h<=1200 or len(pixels)!=w*h*3:raise ValueError('scanout dimensions')
 def chunk(k,d):return struct.pack('>I',len(d))+k+d+struct.pack('>I',zlib.crc32(k+d)&0xffffffff)
 rows=b''.join(b'\0'+pixels[y*w*3:(y+1)*w*3] for y in range(h))
 target.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))
 return hashlib.sha256(pixels).hexdigest()
def run(image,out,label,w,h,keyboard="usb"):
 out.mkdir(parents=True,exist_ok=True);log=out/f'{label}.serial.log';record=out/f'{label}.json'
 if log.exists() or record.exists():raise ValueError('existing evidence')
 with image.open('rb') as f:
  sector=f.read(512)
  if sector[510:]!=b'\x55\xaa' or sector[446]!=0x80 or sector[450]!=0x83:raise ValueError('MBR root partition')
 with tempfile.TemporaryDirectory(prefix='zuno-m8-bios-',dir='/tmp') as t:
  sock=Path(t)/'qmp.sock';cmd=['qemu-system-x86_64','-accel','tcg','-machine','q35','-cpu','max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-snapshot','-no-reboot','-vga','none','-device',f'virtio-gpu-pci,xres={w},yres={h}','-device','qemu-xhci,id=xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image.resolve()},format=raw,if=virtio']
  if keyboard=='ps2':
   idx=cmd.index('usb-kbd');del cmd[idx-1:idx+1]
  proc=None;q=None;shots={};start=time.monotonic();runner=digest(Path(__file__))
  def read():return log.read_text(errors='replace')
  def wait(marker,timeout=240):
   until=time.monotonic()+timeout
   while time.monotonic()<until:
    s=read()
    if marker in s:return s
    if 'ZUNO_M8 ERROR' in s or 'Kernel panic' in s or 'Fontconfig error:' in s or proc.poll() is not None:raise RuntimeError('BIOS guest failure '+str(log))
    time.sleep(.1)
   raise TimeoutError(marker)
  def shot(phase):
   time.sleep(.5);p=out/f'{label}-{phase}.ppm';q.execute('screendump',{'filename':str(p.resolve())});shots[phase]=png(p,p.with_suffix('.png'),(w,h));p.unlink()
  try:
   with log.open('xb') as stream:
    proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=stream,stderr=stream)
    end=time.monotonic()+15
    while not sock.exists():
     if time.monotonic()>end:raise TimeoutError('QMP')
     time.sleep(.05)
    q=QMP(sock);wait('ZUNO_M8 FRAME');host_frame=time.monotonic()-start;shot('launcher')
    q.key('ret');wait('role=settings width=800 height=680');wait('reduced_motion=0 commits=0');wait('role=settings width=800 height=680 maximized=0 activated=1');time.sleep(.3);q.key('f10');wait(f'role=settings width={w} height={h} maximized=1');q.key('spc');wait('reduced_motion=1 commits=1');shot('settings')
    q.key('esc');wait('source=escape')
    wait('M8_INVENTORY_SAVED',180)
    chord(q,'ctrl','alt','f2');time.sleep(1);shot('menu');q.key('6');q.key('ret')
    proc.wait(timeout=90)
   if proc.returncode!=0:raise ValueError('unclean QEMU poweroff')
   s=read()
   if 'M8_DIAGNOSTIC_END' in s:pass # Full inventory is stored on FAT, not assumed from serial.
   row=dict(scope='QEMU BIOS and software preflight only; physical support unverified',label=label,resolution=[w,h],command=cmd,host_frame_seconds=host_frame,image_sha256=digest(image),serial_sha256=digest(log),screenshots=shots,runner_sha256=runner,input_helper_sha256=digest(REPO/'scripts/test_desktop.py'),qmp_helper_sha256=digest(REPO/'scripts/test_graphics.py'))
   record.write_text(json.dumps(row,indent=2)+'\n');print(json.dumps(dict(label=label,scope=row['scope'],host_frame_seconds=host_frame)),flush=True)
  finally:
   if q:q.close()
   if proc and proc.poll() is None:proc.kill();proc.wait()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('image',type=Path);p.add_argument('output',type=Path);p.add_argument('label');p.add_argument('--keyboard',choices=['usb','ps2'],default='usb');p.add_argument('--width',type=int,default=1366);p.add_argument('--height',type=int,default=768);a=p.parse_args();run(a.image,a.output,a.label,a.width,a.height,a.keyboard)
