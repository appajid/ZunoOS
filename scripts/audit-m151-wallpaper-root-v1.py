from pathlib import Path
import subprocess,hashlib,json,sys
arch=sys.argv[1];E=Path('evidence/m15.1-wallpaper-library-v1');root=Path(f'build/m151-wallpaper-library-v1-{arch}/root-v1.squashfs');base=Path(f'build/m1410-r2-{arch}/root-v1.squashfs')
def read(p,n):return subprocess.check_output(['unsquashfs','-cat',str(p),n],stderr=subprocess.DEVNULL)
product=json.loads((E/'native-product-sizes.json').read_text())[arch]
changed={'usr/lib/zunoos/zuno-shell','usr/lib/zunoos/zuno-picker','usr/lib/zunoos/settings/zuno-settings'}
listing=subprocess.check_output(['unsquashfs','-ls',str(root)],text=True);paths={line.removeprefix('squashfs-root/') for line in listing.splitlines() if line.startswith('squashfs-root/')};retained={};updated={}
for n in sorted(paths):
 if not n.startswith('usr/lib/zunoos/'):continue
 try:b=read(root,n)
 except subprocess.CalledProcessError:continue
 if not b.startswith(b'\x7fELF'):continue
 h=hashlib.sha256(b).hexdigest()
 if n in changed:assert h==product['sha256'];updated[n]=h
 else:assert b==read(base,n),n;retained[n]=h
assert len(retained)==8 and len(updated)==3
for n in ['var/lib/dpkg/status','boot/zuno-vmlinuz']:
 assert read(root,n)==read(base,n),n
assets={}
for p in Path('assets/wallpapers/library-v1').glob('*.jpg'):
 b=read(root,'usr/share/zunoos/wallpapers/'+p.name);assert b==p.read_bytes();assets[p.name]=hashlib.sha256(b).hexdigest()
assert len(assets)==20
for n,p in [('etc/systemd/system/zuno-session-bus.service.d/zz-m151-appearance.conf','config/appearance/bus.conf'),('etc/systemd/system/zuno-session.service.d/zz-m151-appearance.conf','config/appearance/session.conf'),('usr/share/zunoos/appearance-default','config/appearance/dark')]:assert read(root,n)==Path(p).read_bytes()
for n in ['usr/lib/zunoos/settings/manifest','usr/share/zuno/sample-bundle/manifest']:
 assert 'sha256='+product['sha256'] in read(root,n).decode()
assert hashlib.sha256(read(root,'usr/share/zuno/sample-bundle/zuno-settings')).hexdigest()==product['sha256']
assert not any('/qa/' in n or 'm9-test-agent' in n or 'm147-observer' in n for n in paths)
old=json.loads(Path('evidence/m14.10-r2/verified-results.json').read_text())['results'][arch]['root_bytes'];growth=root.stat().st_size-old;assert growth<=4*1024**2+256*1024
(E/f'{arch}-root-component-audit.json').write_text(json.dumps({'result':'verified','scope':'wallpaper test root only','retained_ELF':retained,'updated_ELF':updated,'assets':assets,'package_database_unchanged':True,'kernel_unchanged':True,'root_bytes':root.stat().st_size,'root_growth_bytes':growth,'no_QA_observer_in_root':True},indent=2)+'\n')
print('WALLPAPER_ROOT_COMPONENT_AUDIT_PASS',arch)
