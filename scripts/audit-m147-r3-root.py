from pathlib import Path
import subprocess,sys,json,hashlib
arch,version,file=sys.argv[1:];p=Path(file);E=Path('evidence/m14.7-r3');base=Path(f'build/m146-r4-{arch}/root-v1.squashfs')
removed=['usr/lib/zunoos/m9-test-agent','usr/lib/zunoos/m110-test-agent','usr/lib/zunoos/m109-notify-test','usr/lib/zunoos/m110-a11y-gui','usr/lib/zunoos/m110-a11y-denied','usr/lib/zunoos/ipc-check','usr/lib/zunoos/shell-probe','usr/lib/zunoos/boot-evidence','usr/lib/zunoos/qa','etc/systemd/system/zuno-m9-test.service','etc/systemd/system/zuno-test.service','etc/systemd/system/m110-test-agent.service','etc/systemd/system/zunoos-boot-evidence.service','etc/systemd/system/zunoos-boot-evidence.timer']
listing=subprocess.check_output(['unsquashfs','-ls',str(p)],text=True).splitlines();paths={s.removeprefix('squashfs-root/') for s in listing if s.startswith('squashfs-root/')}
for n in removed:assert n not in paths and not any(s.startswith(n+'/') for s in paths),n
for n in paths:
 if n.startswith('etc/systemd/'):
  assert not any(s in n for s in ['zuno-m9-test','m110-test-agent','zunoos-boot-evidence']),n
  r=subprocess.run(['unsquashfs','-cat',str(p),n],capture_output=True)
  if r.returncode==0:assert b'/usr/lib/zunoos/m9-test-agent' not in r.stdout and b'/usr/lib/zunoos/qa/' not in r.stdout and b'zuno-m147-observer' not in r.stdout,n
for n in paths:
 if n.startswith(('usr/lib/zunoos/','etc/systemd/system/zuno','etc/zunoos/')) and n not in ('usr/lib/zunoos/system-version','usr/lib/zunoos/zuno-shell'):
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
 old=subprocess.check_output(['unsquashfs','-cat',str(base),n]);assert old==r.stdout,(version,n)
 native[n]={'bytes':len(old),'sha256':hashlib.sha256(old).hexdigest()}
assert len(native)==(10 if version=='badboot' else 11),(version,len(native))
for n,src in [('etc/zunoos/session-bus.conf','config/session-bus-policy/session-bus-r4.conf'),('etc/systemd/system/zuno-session-guard.service','config/session-lifecycle/guard.service'),('etc/systemd/system/zuno-session.service.d/zz-m145-lifecycle.conf','config/session-lifecycle/session.conf'),('etc/systemd/system/zuno-app.service.d/zz-m143-runtime.conf','config/session-isolation/app.conf'),('etc/systemd/system/zuno-session.service.d/zz-m143-runtime.conf','config/session-isolation/session.conf')]:
 assert subprocess.check_output(['unsquashfs','-cat',str(p),n])==Path(src).read_bytes(),n
(E/f'{arch}-{version}-root-separation.json').write_text(json.dumps({'result':'verified','removed_paths':removed,'retained_project_elf':native,'normal_initrd':'separately byte-compared to unchanged M14.6','version':version},indent=2)+'\n')
print('M147_ROOT_QA_ABSENT',arch,version,len(native))
