from pathlib import Path
import subprocess,json
E=Path('evidence/a3.3.2-r1')
assert 'A332_COMPILER_AUDITS_PASS' in (E/'state-audits.log').read_text()
for a in ['arm64','amd64']:assert json.loads((E/(a+'-trust-state.json')).read_text())['result']=='verified'
assert not subprocess.check_output(['losetup','-a'],text=True).strip()
assert not any(p.startswith('/var/tmp/zuno-compiler.') for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines())
subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True);assert 'ro' in subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip().split(',')
(E/'compiler-final-clean.json').write_text(json.dumps({'result':'verified before shutdown','loops_detached':True,'SDK_mounts_absent':True,'root_readonly':True},indent=2)+'\n')
subprocess.run(['sync'],check=True);subprocess.run(['poweroff','-f'],check=True)
