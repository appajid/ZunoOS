#!/usr/bin/env python3
"""Package completed source/evidence only; never includes keys or bulk VM disks."""
import hashlib,json,zipfile,shutil,re
from pathlib import Path
R=Path.cwd();E=R/'evidence/m10-release';verified=json.loads((E/'verified-results.json').read_text());assert 'milestone complete' in verified['status'] and verified['physical_arm64']=='pending'
assert json.loads((E/'final-artifacts.json').read_text())['artifacts']
report=(R/'docs/M10-closure.md').read_text();assert 'Status: qualification in progress' not in report
name='ZunoOS_M10_Complete_Verified_Results_2026-11-15';local=R.parent/(name+'.txt');assert not local.exists()
local.write_text(report)
dest=Path('/Volumes/Macintosh HD2/ZunoOS/artifacts/m10-complete-20261115');dest.mkdir(parents=True,exist_ok=False)
for p in [local,E/'verified-results.json',E/'final-artifacts.json']:shutil.copy2(p,dest/p.name)
dirs=['app-native','app-runtime','assets','auth','compositor','config','controls','desktop-native','desktop-runtime','docs','graphics','hardware-native','native','platform','scripts','src','tests','updates','wifi-recovery']
files=[R/n for n in ['AGENTS.md','README.md','Cargo.toml','Cargo.lock','.gitignore']]
for n in dirs:files.extend(p for p in (R/n).rglob('*') if p.is_file() and not p.is_symlink())
for n in ['m10-release','m10-ab2','m10.9','m10.10','m10-closure','m10-acceptance','m10-final']:
 files.extend(p for p in (R/'evidence'/n).rglob('*') if p.is_file() and not p.is_symlink() and (p.suffix.lower() in ['.json','.txt','.log','.exit','.png','.cpp','.hpp','.sh','.py','.conf','.service','.socket','.tsv','.cfg','.sha256','.md'] or 'frozen-config' in p.parts))
for n in range(1,9):files.append(R/('evidence/m10/verified-results.json' if n==1 else f'evidence/m10.{n}/verified-results.json'))
files=sorted(set(p for p in files if p.name!='.DS_Store' and '__pycache__' not in p.parts and p.name!='storage.local.json' and '.local.' not in p.name and not p.name.endswith('.key.pem')))
assert all(not p.is_symlink() and p.is_relative_to(R) and p.stat().st_size<16*1024*1024 for p in files)
for p in files:
 assert not re.search(rb'(?m)^-----BEGIN (?:RSA |EC )?PRIVATE KEY-----\r?$',p.read_bytes()),'private key material in archive input: '+str(p)
inputs={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
archive=dest/'ZunoOS_M10_Source_and_Verification_2026-11-15.zip'
with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(p,'zunoos/'+str(p.relative_to(R)))
 z.writestr('zunoos/ARCHIVE-SHA256.json',json.dumps(inputs,indent=2)+'\n')
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for p,h in inputs.items():assert hashlib.sha256(z.read('zunoos/'+p)).hexdigest()==h
 for n in z.namelist():assert not n.endswith('.key.pem') and '/build/' not in n and not n.endswith('storage.local.json')
for p in [local,E/'verified-results.json',E/'final-artifacts.json']:assert hashlib.sha256(p.read_bytes()).digest()==hashlib.sha256((dest/p.name).read_bytes()).digest()
record={'result':'verified','archive':str(archive),'source_evidence_file_count':len(files),'archive_bytes':archive.stat().st_size,'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'report':str(local),'hd2_report':str(dest/local.name),'private_keys_and_local_config':'excluded','bulk_images':'separate HD2 artifacts, not in source archive','physical_arm64':'pending'}
(E/'delivery.json').write_text(json.dumps(record,indent=2)+'\n');(dest/'delivery.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record,indent=2))
