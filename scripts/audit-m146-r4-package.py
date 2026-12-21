from pathlib import Path
import subprocess,tarfile,io,json,hashlib
p=Path('build/m146-r4-common/zuno-session-bus-policy_0.14.6+qa3_all.deb')
expected={'./etc/zunoos/session-bus.conf':Path('config/session-bus-policy/session-bus-r4.conf')};seen={}
for section in ['data','control']:
 b=subprocess.check_output(['ar','-p',str(p),section+'.tar.xz'])
 with tarfile.open(fileobj=io.BytesIO(b),mode='r:xz') as tf:
  for m in tf:
   assert m.isdir() or m.isfile();assert m.uid==0 and m.gid==0
   if not m.isfile():continue
   v=tf.extractfile(m).read()
   if section=='data':
    assert m.name in expected and m.mode==0o644 and v==expected[m.name].read_bytes();seen[m.name]=hashlib.sha256(v).hexdigest()
   else:
    assert m.name=='./control';s=v.decode();assert 'Version: 0.14.6+qa3\n' in s and 'Architecture: all\n' in s
assert set(seen)==set(expected)
Path('evidence/m14.6-r4/package-audit.json').write_text(json.dumps({'result':'verified','package':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'data_files':seen,'no_executable_or_maintainer_scripts':True},indent=2)+'\n')
print('M145_PACKAGE_AUDIT_PASS')
