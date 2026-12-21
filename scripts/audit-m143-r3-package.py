from pathlib import Path
import subprocess,tarfile,io,json,hashlib
p=Path('build/m143-r3-common/zuno-session-isolation_0.14.3+qa1_all.deb');old=Path('build/m143-r2-common')/p.name
assert p.read_bytes()==old.read_bytes()
expected={'./etc/systemd/system/zuno-session.service.d/zz-m143-runtime.conf':Path('config/session-isolation/session.conf'),'./etc/systemd/system/zuno-app.service.d/zz-m143-runtime.conf':Path('config/session-isolation/app.conf')}
seen={}
for section in ['data','control']:
 b=subprocess.check_output(['ar','-p',str(p),section+'.tar.xz'])
 with tarfile.open(fileobj=io.BytesIO(b),mode='r:xz') as tf:
  for m in tf:
   assert m.isdir() or m.isfile(),m.name
   assert m.uid==0 and m.gid==0
   if not m.isfile():continue
   v=tf.extractfile(m).read()
   if section=='data':
    assert m.name in expected and m.mode==0o644 and v==expected[m.name].read_bytes(),m.name
    seen[m.name]=hashlib.sha256(v).hexdigest()
   else:
    assert m.name=='./control'
    s=v.decode();assert 'Version: 0.14.3+qa1\n' in s and 'Architecture: all\n' in s
assert set(seen)==set(expected)
Path('evidence/m14.3-r3/package-audit.json').write_text(json.dumps({'result':'verified','package':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'data_files':seen,'no_executable_or_maintainer_scripts':True,'R2_package_byte_identity':True},indent=2)+'\n')
print('M143_PACKAGE_CONTENTS_PASS')
