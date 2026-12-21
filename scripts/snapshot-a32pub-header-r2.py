from pathlib import Path
import json,hashlib,time,sys
E=Path('evidence/a3.2-publish-r2');a=sys.argv[1];r=E/(a+'-fault-runtime.json');end=time.monotonic()+2400
while not r.exists():
 assert time.monotonic()<end;time.sleep(1)
d=Path('build/a32pub-r2-'+a);p=d/'published.luks-header';s=p.stat();assert s.st_mode&0o777==0o600
out=E/(a+'-private-header-preservation.json');assert not out.exists();out.write_text(json.dumps({'private_backup_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'private_backup_bytes':s.st_size,'mode':'0o600','raw_backup_excluded_from_evidence':True},indent=2)+'\n');print('PRIVATE_HEADER_DIGEST_RECORDED',a,flush=True)
