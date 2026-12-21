from pathlib import Path
import subprocess,hashlib,json,sys
arch=sys.argv[1];E=Path('evidence/m15.1-input-v1');root=Path(f'build/m151-input-v4-{arch}/root-v1.squashfs');base=Path(f'build/m1410-r2-{arch}/root-v1.squashfs')
def read(p,n):return subprocess.check_output(['unsquashfs','-cat',str(p),n],stderr=subprocess.DEVNULL)
products=json.loads((E/f'{arch}-native-products.json').read_text());changed={'usr/lib/zunoos/zuno-shell','usr/lib/zunoos/zuno-picker','usr/lib/zunoos/settings/zuno-settings'};module='usr/lib/zunoos/compositor/keyboard.so'
paths={line.removeprefix('squashfs-root/') for line in subprocess.check_output(['unsquashfs','-ls',str(root)],text=True).splitlines() if line.startswith('squashfs-root/')};retained={};updated={}
for n in sorted(paths):
 if not n.startswith('usr/lib/zunoos/'):continue
 try:b=read(root,n)
 except subprocess.CalledProcessError:continue
 if not b.startswith(b'\x7fELF'):continue
 h=hashlib.sha256(b).hexdigest()
 if n in changed:assert h==products['product']['sha256'];updated[n]=h
 elif n==module:assert h==products['keyboard_module']['sha256'];updated[n]=h
 else:assert b==read(base,n),n;retained[n]=h
assert len(retained)==8 and len(updated)==4
for n in ['var/lib/dpkg/status','boot/zuno-vmlinuz','usr/share/X11/xkb/symbols/in','usr/share/X11/xkb/symbols/us','usr/share/doc/xkb-data/copyright']:
 assert read(root,n)==read(base,n),n
assets={}
for p in Path('assets/wallpapers/library-v1').glob('*.jpg'):
 b=read(root,'usr/share/zunoos/wallpapers/'+p.name);assert b==p.read_bytes();assets[p.name]=hashlib.sha256(b).hexdigest()
fonts={}
for p in Path('assets/fonts/indic-v1').glob('*.ttf'):
 b=read(root,'usr/share/fonts/truetype/zuno-indic/'+p.name);assert b==p.read_bytes();fonts[p.name]=hashlib.sha256(b).hexdigest()
assert len(assets)==20 and len(fonts)==5
assert read(root,'usr/share/doc/zuno-indic-fonts/copyright')==Path('assets/fonts/indic-v1/COPYRIGHT').read_bytes()
assert read(root,'etc/systemd/system/zuno-session.service.d/zz-m151-input.conf')==Path('config/input/compositor.conf').read_bytes()
for n in ['usr/lib/zunoos/settings/manifest','usr/share/zuno/sample-bundle/manifest']:assert 'sha256='+products['product']['sha256'] in read(root,n).decode()
assert hashlib.sha256(read(root,'usr/share/zuno/sample-bundle/zuno-settings')).hexdigest()==products['product']['sha256']
assert not any('/qa/' in n or 'm9-test-agent' in n or 'm147-observer' in n for n in paths)
old=json.loads(Path('evidence/m14.10-r2/verified-results.json').read_text())['results'][arch]['root_bytes'];growth=root.stat().st_size-old;assert growth<=5*1024**2+256*1024
(E/f'{arch}-root-audit.json').write_text(json.dumps({'result':'verified','scope':'input feature root only','retained_ELF':retained,'updated_ELF':updated,'wallpapers':assets,'Indic_fonts':fonts,'font_license_installed':True,'package_database_kernel_XKB_database_unchanged':True,'root_bytes':root.stat().st_size,'root_growth_bytes':growth,'no_QA_observer_in_root':True},indent=2)+'\n')
print('INPUT_ROOT_COMPONENT_AUDIT_PASS',arch)
