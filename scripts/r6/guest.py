"""Run one disposable R6 enrollment check under the external serialization lock."""
import hashlib, json, os, runpy, sys
from pathlib import Path

here=Path(__file__).resolve().parent
suite=runpy.run_path(str(here.parent/'a33-enroll-qemu.py'))
check=runpy.run_path(str(here/'enroll.py'))
arch=sys.argv[1]
base=Path('/Volumes/Macintosh HD2/ZunoOS/build')
evidence=base/'managed-alpha-1319-r6-custody-01'
proof=json.loads((evidence/('qualification-'+hashlib.sha256((here/'enroll.py').read_bytes()).hexdigest()[:12]+'.json')).read_bytes())
directory=evidence/proof['public']
target=evidence/sys.argv[2]
request=(directory/'qualification-request.txt').read_bytes()
assert proof['production'] is False and proof['verified']==['A','B'] and arch in ('arm64','amd64')
assert target.resolve().parent==evidence and not target.is_symlink()
assert hashlib.sha256(request).hexdigest()==proof['request']!=check['REQUEST_PIN']
assert b'channel=qualification\n' in request and proof['temporary_folder_removed']
nonce=request.decode().split('nonce=')[1].strip()
files=suite['read_public'](directory/'public-enrollment', check['OPENSSL'])
assert len(files)==13 and hashlib.sha256(files['enrollment.txt']).hexdigest()==proof['pin']
check['check_records'](directory, request, proof['pin'])
rec=suite['run'](arch,(base/('a32cleanup-r1-'+arch)).resolve(),files,proof['pin'],'qualification',nonce,target)
log=(target/rec['serial_log']).read_text(errors='replace').splitlines()
assert any(x.startswith('ENROLLMENT_RUNTIME '+('aarch64' if arch=='arm64' else 'x86_64')+' ') and
           x.endswith('loopback-only no-host-shares') for x in log)
assert log.count('ENROLLMENT_SUITE_COMPLETE')==1 and not any('ENROLLMENT_UNEXPECTED_ACCEPT' in x for x in log)
assert len(rec['refused'])==6 and all(log.count('ENROLLMENT_REFUSED '+x)==1 for x in rec['refused'])
rec.update(channel='qualification',pin=proof['pin'],request=proof['request'],physical_arm64='pending',production=False)
with (target/'guest.json').open('x') as f: json.dump(rec,f,indent=2)
