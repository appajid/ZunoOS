from pathlib import Path
import subprocess,tarfile,io,json,hashlib
rows={}
for a in ['arm64','amd64']:
 p=Path(f'build/m144-r3-{a}/zuno-compositor-fixes_0.14.4+qa3_{a}.deb')
 expected={'./usr/lib/zunoos/compositor/desktop-shell.so':(p.parent/'desktop-shell.so',0o755),'./etc/systemd/system/zuno-session.service.d/zz-m144-compositor.conf':(Path('config/desktop/compositor-m144.conf'),0o644)}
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
     assert m.name in expected
     q,mode=expected[m.name];assert m.mode==mode and v==q.read_bytes()
     seen[m.name]=hashlib.sha256(v).hexdigest()
    else:
     assert m.name=='./control';s=v.decode();assert 'Version: 0.14.4+qa3\n' in s and f'Architecture: {a}\n' in s
 assert set(seen)==set(expected)
 rows[a]={'package':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'data_files':seen,'no_maintainer_scripts':True}
Path('evidence/m14.4-r3/package-audit.json').write_text(json.dumps({'result':'verified','architectures':rows},indent=2)+'\n');print('M144_PACKAGE_CONTENTS_PASS')
