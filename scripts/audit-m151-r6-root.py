from pathlib import Path
import subprocess,sys,json,hashlib
arch,version,file=sys.argv[1:];p=Path(file);E=Path('evidence/m15.1-r6');base=Path(f'build/m151-compact-v3-{arch}/root-v1.squashfs')
changed={'usr/lib/zunoos/zuno-shell','usr/lib/zunoos/zuno-picker','usr/lib/zunoos/settings/zuno-settings'}
keyboard='usr/lib/zunoos/compositor/keyboard.so'
new_config={'etc/systemd/system/zuno-session-bus.service.d/zz-m151-appearance.conf','etc/systemd/system/zuno-session.service.d/zz-m151-appearance.conf'}
exceptions=new_config|changed|{keyboard}|{'usr/lib/zunoos/system-version','usr/lib/zunoos/settings/manifest'}
removed=['usr/lib/zunoos/m9-test-agent','usr/lib/zunoos/m110-test-agent','usr/lib/zunoos/m109-notify-test','usr/lib/zunoos/m110-a11y-gui','usr/lib/zunoos/m110-a11y-denied','usr/lib/zunoos/ipc-check','usr/lib/zunoos/shell-probe','usr/lib/zunoos/boot-evidence','usr/lib/zunoos/qa','etc/systemd/system/zuno-m9-test.service','etc/systemd/system/zuno-test.service','etc/systemd/system/m110-test-agent.service','etc/systemd/system/zunoos-boot-evidence.service','etc/systemd/system/zunoos-boot-evidence.timer']
listing=subprocess.check_output(['unsquashfs','-ls',str(p)],text=True).splitlines();paths={s.removeprefix('squashfs-root/') for s in listing if s.startswith('squashfs-root/')}
for n in removed:assert n not in paths and not any(s.startswith(n+'/') for s in paths),n
for n in paths:
 if n.startswith('etc/systemd/'):
  assert not any(s in n for s in ['zuno-m9-test','m110-test-agent','zunoos-boot-evidence']),n
  r=subprocess.run(['unsquashfs','-cat',str(p),n],capture_output=True)
  if r.returncode==0:assert b'/usr/lib/zunoos/m9-test-agent' not in r.stdout and b'/usr/lib/zunoos/qa/' not in r.stdout and b'zuno-m147-observer' not in r.stdout,n
for n in paths:
 if n.startswith(('usr/lib/zunoos/','etc/systemd/system/zuno','etc/zunoos/')) and n not in exceptions:
  r=subprocess.run(['unsquashfs','-cat',str(p),n],capture_output=True)
  if r.returncode==0:
   old=subprocess.run(['unsquashfs','-cat',str(base),n],capture_output=True)
   assert old.returncode==0 and old.stdout==r.stdout,('retained component',n)
fstab=subprocess.check_output(['unsquashfs','-cat',str(p),'etc/fstab']);assert b'm9bundles' not in fstab and b'9p' not in fstab
native={}
for n in paths:
 if not n.startswith('usr/lib/zunoos/'):continue
 r=subprocess.run(['unsquashfs','-cat',str(p),n],capture_output=True)
 if r.returncode or r.stdout[:4]!=b'\x7fELF':continue
 old=subprocess.check_output(['unsquashfs','-cat',str(base),n])
 if n==keyboard:assert r.stdout==Path(f'build/m151-r6-{arch}/keyboard.so').read_bytes()
 elif n in changed:
  expected=Path(f'build/m151-r6-{arch}/'+('zuno-controls' if n.endswith('/zuno-controls') else 'zuno-settings')).read_bytes();assert r.stdout==expected,(version,n)
 else:assert old==r.stdout,(version,n)
 native[n]={'bytes':len(r.stdout),'sha256':hashlib.sha256(r.stdout).hexdigest(),'relation':'new input module' if n==keyboard else 'rebuilt C++ role' if n in changed else 'retained M14.10'}
assert len(native)==(11 if version=='badboot' else 12),(version,len(native))
for n,src in [('etc/zunoos/session-bus.conf','config/input/session-bus-menu-v1.conf'),('etc/systemd/system/zuno-session-guard.service','config/session-lifecycle/guard.service'),('etc/systemd/system/zuno-session.service.d/zz-m145-lifecycle.conf','config/session-lifecycle/session.conf'),('etc/systemd/system/zuno-app.service.d/zz-m143-runtime.conf','config/session-isolation/app.conf'),('etc/systemd/system/zuno-session.service.d/zz-m143-runtime.conf','config/session-isolation/session.conf')]:
 assert subprocess.check_output(['unsquashfs','-cat',str(p),n])==Path(src).read_bytes(),n
for n in ['usr/lib/zunoos/settings/manifest','usr/share/zuno/sample-bundle/manifest']:
 newtext=subprocess.check_output(['unsquashfs','-cat',str(p),n]).decode().splitlines()
 oldtext=subprocess.check_output(['unsquashfs','-cat',str(base),n]).decode().splitlines()
 assert [l for l in newtext if not l.startswith('sha256=')]==[l for l in oldtext if not l.startswith('sha256=')]
assert subprocess.check_output(['unsquashfs','-cat',str(p),'usr/share/zuno/sample-bundle/zuno-settings'])==Path(f'build/m151-r6-{arch}/zuno-settings').read_bytes()
manifest=subprocess.check_output(['unsquashfs','-cat',str(p),'usr/lib/zunoos/settings/manifest']).decode();assert 'sha256='+hashlib.sha256(Path(f'build/m151-r6-{arch}/zuno-settings').read_bytes()).hexdigest() in manifest
assert sum(n not in changed and n!=keyboard for n in native)==8
(E/f'{arch}-{version}-root-separation.json').write_text(json.dumps({'result':'verified','removed_paths':removed,'retained_project_elf':native,'normal_initrd':'separately byte-compared to unchanged M14.8','version':version},indent=2)+'\n')
print('M1410_ROOT_QA_ABSENT',arch,version,len(native))

for n,src in [('etc/systemd/system/zuno-session-bus.service.d/zz-m151-appearance.conf','config/appearance/bus.conf'),('etc/systemd/system/zuno-session.service.d/zz-m151-appearance.conf','config/appearance/session.conf'),('usr/share/zunoos/appearance-default','config/appearance/dark')]:
 assert subprocess.check_output(['unsquashfs','-cat',str(p),n])==Path(src).read_bytes(),n

for asset in Path('assets/wallpapers/library-v1').glob('*.jpg'):
 assert subprocess.check_output(['unsquashfs','-cat',str(p),'usr/share/zunoos/wallpapers/'+asset.name])==asset.read_bytes()
assert 'assets/wallpapers/ZunoOS_Wallpaper_1_4K.png' not in paths

for asset in Path('assets/fonts/indic-v1').glob('*.ttf'):
 assert subprocess.check_output(['unsquashfs','-cat',str(p),'usr/share/fonts/truetype/zuno-indic/'+asset.name])==asset.read_bytes()
assert subprocess.check_output(['unsquashfs','-cat',str(p),'usr/share/doc/zuno-indic-fonts/copyright'])==Path('assets/fonts/indic-v1/COPYRIGHT').read_bytes()
for name in ['var/lib/dpkg/status','usr/share/X11/xkb/symbols/us','usr/share/X11/xkb/symbols/in']:
 assert subprocess.check_output(['unsquashfs','-cat',str(p),name])==subprocess.check_output(['unsquashfs','-cat',str(base),name])
assert subprocess.check_output(['unsquashfs','-cat',str(p),'etc/systemd/system/zuno-session.service.d/zz-m151-input.conf'])==Path('config/input/compositor.conf').read_bytes()

assert subprocess.check_output(['unsquashfs','-cat',str(p),'etc/xdg/weston/weston.ini'])==subprocess.check_output(['unsquashfs','-cat',str(base),'etc/xdg/weston/weston.ini'])
