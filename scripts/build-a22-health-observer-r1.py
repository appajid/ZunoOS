from pathlib import Path
import sys,subprocess,tempfile,json,hashlib
arch=sys.argv[1];assert arch in ['arm64','amd64']
D=Path(f'build/a22-health-r1-{arch}');E=Path('evidence/a2.2-health-r1');assert not (D/'observer-initrd.img').exists()
def entry(name,data,ino):
 n=name.encode()+b'\0';v=[ino,0o100755,0,0,1,0,len(data),0,0,0,0,len(n),0];out=b'070701'+b''.join(f'{x:08x}'.encode() for x in v)+n;out+=bytes((-len(out))%4);out+=data;out+=bytes((-len(data))%4);return out
with tempfile.TemporaryDirectory() as t:
 subprocess.run(['mount','-t','tmpfs','-o','size=128M','tmpfs',t],check=True)
 try:
  p=Path(t)/'ir';subprocess.run(['unmkinitramfs',str(D/'initrd.img'),str(p)],check=True)
  order=next(p.rglob('scripts/init-bottom/ORDER')).read_bytes();anchor=b'/scripts/init-bottom/udev "$@"';assert order.count(anchor)==1
  new=order.replace(anchor,b'/scripts/init-bottom/01-zuno-m147 "$@"\n\n'+anchor);hook=Path('tests/a22/health-initramfs-bottom').read_bytes()
  appendix=entry('scripts/init-bottom/01-zuno-m147',hook,1)+entry('scripts/init-bottom/ORDER',new,2)+entry('TRAILER!!!',b'',3)
  original=(D/'initrd.img').read_bytes();data=original+bytes((-len(original))%4)+appendix;(D/'observer-initrd.img').write_bytes(data)
  (E/f'{arch}-sidecar.json').write_text(json.dumps({'scope':'A2.2 observer only; all product login integration is installed in ordinary root','profile':str(D),'original_bytes':len(original),'original_sha256':hashlib.sha256(original).hexdigest(),'observer_sha256':hashlib.sha256(data).hexdigest(),'entries':{'scripts/init-bottom/01-zuno-m147':hashlib.sha256(hook).hexdigest(),'scripts/init-bottom/ORDER':hashlib.sha256(new).hexdigest()},'original_prefix_identical':True},indent=2)+'\n')
 finally:subprocess.run(['umount',t],check=True)
