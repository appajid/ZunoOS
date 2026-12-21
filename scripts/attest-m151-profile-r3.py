from pathlib import Path
import subprocess,json,re,sys,hashlib
arch=sys.argv[1];assert arch in ['arm64','amd64'];root=Path(f'build/m1410-r2-{arch}/root-v1.squashfs');E=Path('evidence/m15.1-r3')
def table(name):
 b=subprocess.check_output(['unsquashfs','-cat',str(root),'etc/'+name]);return b,{l.split(':')[0]:l.split(':') for l in b.decode().splitlines() if l and not l.startswith('#')}
p,users=table('passwd');g,groups=table('group');values={'session_uid':int(users['zuno'][2]),'app_uid':int(users['zuno-app'][2]),'app_group':int(groups['zuno-app'][2])};source=Path('hardware-native/skin.hpp').read_text()
for key,value in values.items():
 m=re.search(r'\b'+key+r'\s*=\s*(\d+)',source);assert m and int(m[1])==value,(key,value)
assert values=={'session_uid':996,'app_uid':993,'app_group':988}
(E/f'{arch}-baseline-identities.json').write_text(json.dumps({'result':'verified','source':str(root),'values':values,'passwd_sha256':hashlib.sha256(p).hexdigest(),'group_sha256':hashlib.sha256(g).hexdigest(),'Cxx_constants_match_verified_baseline':True},indent=2)+'\n');print('M151_BASELINE_IDENTITIES_VERIFIED',arch,values)
