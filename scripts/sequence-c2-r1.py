from pathlib import Path
import subprocess,time,sys,json
arch,revision=sys.argv[1:];assert arch in ['arm64','amd64'];E=Path('evidence/c2-r1');end=time.monotonic()+18000
while not (E/(arch+'-media-'+revision+'.json')).exists():assert time.monotonic()<end;time.sleep(2)
media=json.loads((E/(arch+'-media-'+revision+'.json')).read_text());layout=json.loads((E/(arch+'-corrected-template.json')).read_text());assert media['template_sha256']==layout['template_sha256']
for script,args,record in [('run-c2-independent-r1.py',[arch,revision],arch+'-independent-'+revision+'-runtime.json'),('run-c2-desktop-r1.py',[arch,'normal',revision],arch+'-normal-'+revision+'-runtime.json'),('run-c2-desktop-r1.py',[arch,'cold',revision],arch+'-cold-'+revision+'-runtime.json')]:
 p=E/record
 if p.exists():assert json.loads(p.read_text())['result'].startswith('verified')
 else:subprocess.run([sys.executable,'scripts/'+script,*args],check=True)
print('C2_ARCH_RUNTIME_SEQUENCE_PASS',arch,revision,flush=True)
