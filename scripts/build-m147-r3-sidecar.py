from pathlib import Path
import sys,subprocess,tempfile,json,hashlib
arch=sys.argv[1];D=Path(f'build/m147-r3-{arch}');E=Path('evidence/m14.7-r3')
def entry(name,data,ino):
 n=name.encode()+b'\0';v=[ino,0o100755,0,0,1,0,len(data),0,0,0,0,len(n),0];h=b'070701'+b''.join(f'{x:08x}'.encode() for x in v);out=h+n;out+=bytes((-len(out))%4);out+=data;out+=bytes((-len(data))%4);return out
with tempfile.TemporaryDirectory() as t:
 subprocess.run(['mount','-t','tmpfs','-o','size=128M','tmpfs',t],check=True)
 try:
  p=Path(t)/'ir';subprocess.run(['unmkinitramfs',str(D/'initrd.img'),str(p)],check=True)
  order=next(p.rglob('scripts/init-bottom/ORDER')).read_bytes();anchor=b'/scripts/init-bottom/udev "$@"';assert order.count(anchor)==1
  new=order.replace(anchor,b'/scripts/init-bottom/01-zuno-m147 "$@"\n\n'+anchor)
  hook=Path('tests/m147-r3/initramfs-bottom').read_bytes()
  appendix=entry('scripts/init-bottom/01-zuno-m147',hook,1)+entry('scripts/init-bottom/ORDER',new,2)+entry('TRAILER!!!',b'',3)
  original=(D/'initrd.img').read_bytes();data=original+bytes((-len(original))%4)+appendix
  (D/'observer-initrd.img').write_bytes(data)
  (E/f'{arch}-sidecar.json').write_text(json.dumps({'scope':'diagnostic only; never normal slot initrd','original_bytes':len(original),'original_sha256':hashlib.sha256(original).hexdigest(),'observer_bytes':len(data),'observer_sha256':hashlib.sha256(data).hexdigest(),'original_prefix_identical':data[:len(original)]==original,'entries':{'scripts/init-bottom/01-zuno-m147':hashlib.sha256(hook).hexdigest(),'scripts/init-bottom/ORDER':hashlib.sha256(new).hexdigest()},'original_order':order.decode(),'diagnostic_order':new.decode()},indent=2)+'\n')
 finally:subprocess.run(['umount',t],check=True)
