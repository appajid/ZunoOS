from pathlib import Path
import subprocess,hashlib,json,sys,xml.etree.ElementTree as ET
arch=sys.argv[1];E=Path('evidence/m15.1-input-menu-v1');root=Path(f'build/m151-compact-v3-{arch}/root-v1.squashfs');base=Path(f'build/m151-input-v4-{arch}/root-v1.squashfs')
def read(p,n):return subprocess.check_output(['unsquashfs','-cat',str(p),n],stderr=subprocess.DEVNULL)
product=json.loads((E/f'{arch}-native-product.json').read_text());changed={'usr/lib/zunoos/zuno-shell','usr/lib/zunoos/zuno-picker','usr/lib/zunoos/settings/zuno-settings'}
paths={line.removeprefix('squashfs-root/') for line in subprocess.check_output(['unsquashfs','-ls',str(root)],text=True).splitlines() if line.startswith('squashfs-root/')};retained={};updated={}
for n in sorted(paths):
 if not n.startswith('usr/lib/zunoos/'):continue
 try:b=read(root,n)
 except subprocess.CalledProcessError:continue
 if not b.startswith(b'\x7fELF'):continue
 h=hashlib.sha256(b).hexdigest()
 if n in changed:assert h==product['sha256'];updated[n]=h
 else:assert b==read(base,n),n;retained[n]=h
assert len(retained)==9 and len(updated)==3
for n in ['var/lib/dpkg/status','boot/zuno-vmlinuz','etc/passwd','usr/share/X11/xkb/symbols/in','usr/share/X11/xkb/symbols/us']:
 assert read(root,n)==read(base,n),n
passwd={l.split(':')[0]:int(l.split(':')[2]) for l in read(root,'etc/passwd').decode().splitlines()};assert passwd['zuno']==996 and passwd['zuno-app']==993 and passwd['root']==0
for prefix,files in [('usr/share/zunoos/wallpapers',Path('assets/wallpapers/library-v1').glob('*.jpg')),('usr/share/fonts/truetype/zuno-indic',Path('assets/fonts/indic-v1').glob('*.ttf'))]:
 for p in files:assert read(root,prefix+'/'+p.name)==p.read_bytes()
assert read(root,'usr/share/doc/zuno-indic-fonts/copyright')==Path('assets/fonts/indic-v1/COPYRIGHT').read_bytes()
policy=read(root,'etc/zunoos/session-bus.conf');assert policy==Path('config/input/session-bus-menu-v1.conf').read_bytes()
new=ET.fromstring(policy);old=ET.fromstring(read(base,'etc/zunoos/session-bus.conf'));removed=[]
for p in new.findall('policy'):
 for rule in list(p):
  if rule.get('own')=='org.zunoos.Keyboard1' or rule.get('send_destination')=='org.zunoos.Keyboard1':removed.append(dict(rule.attrib));p.remove(rule)
def tree(e):return e.tag,sorted(e.attrib.items()),[tree(c) for c in e]
assert len(removed)==3 and tree(new)==tree(old),'only explicit keyboard owner/Get/Select policy additions permitted'
for n in ['usr/lib/zunoos/settings/manifest','usr/share/zuno/sample-bundle/manifest']:assert 'sha256='+product['sha256'] in read(root,n).decode()
assert hashlib.sha256(read(root,'usr/share/zuno/sample-bundle/zuno-settings')).hexdigest()==product['sha256']
assert not any('/qa/' in n or 'm9-test-agent' in n or 'm147-observer' in n for n in paths)
assert root.stat().st_size-base.stat().st_size<=256*1024
old_native=Path(f'build/m1410-r2-{arch}/zuno-settings');assert product['bytes']-old_native.stat().st_size<=64*1024
(E/f'{arch}-root-audit.json').write_text(json.dumps({'result':'verified','retained_project_ELFs':retained,'updated_CPP_roles':updated,'package_database_kernel_XKB_fonts_wallpapers_unchanged':True,'target_UID_mapping':{u:passwd[u] for u in ['zuno','zuno-app','root']},'only_three_narrow_policy_additions':removed,'root_bytes':root.stat().st_size,'root_growth_over_input_v1_bytes':root.stat().st_size-base.stat().st_size,'native_growth_over_M14_10_bytes':product['bytes']-old_native.stat().st_size,'no_QA_observer_in_root':True},indent=2)+'\n');print('COMPACT_ROOT_AUDIT_PASS',arch)
