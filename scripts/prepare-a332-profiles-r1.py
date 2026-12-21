from pathlib import Path
import json
for a in ['arm64','amd64']:
 d=Path('build/a332-r1-'+a)/'public-policy'
 if not d.exists():
  import shutil
  d.mkdir()
  for p in Path('build/a332-public-r2').iterdir():shutil.copyfile(p,d/p.name)
  source=(Path('build/a332-r1-arm64/public-policy')/'rauc.conf').read_text().replace('arm64',a);(d/'rauc.conf').write_text(source)
 source=(d/'rauc.conf').read_text()
 for profile in ['fresh','stale','missing','invalid']:
  (d/('rauc-'+profile+'.conf')).write_text(source.replace('fresh-keyring.pem',profile+'-keyring.pem'))
 b=Path('build/a332-r1-'+a)/'bundles';m=json.loads((b/'cases.json').read_text())
 for profile in ['stale','missing','invalid']:m['cases'].append({'kind':'bundle','name':'good','profile':profile,'expected':2})
 data=bytearray((b/'bundles/good.raucb').read_bytes());data[1024]^=1;(b/'bundles/payload-tamper.raucb').write_bytes(data);m['cases'].append({'kind':'bundle','name':'payload-tamper','expected':2});(b/'cases.json').write_text(json.dumps(m,indent=2)+'\n')
