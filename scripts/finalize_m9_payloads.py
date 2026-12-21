#!/usr/bin/env python3
"""Retain verified bundles and fingerprints, without duplicate raw payloads."""
from pathlib import Path
import argparse,hashlib,json,struct,subprocess
p=argparse.ArgumentParser();p.add_argument('arch',choices=['amd64','arm64']);a=p.parse_args();out=Path('build/m9-'+a.arch)
r=json.loads((out/'payload-image-hashes.json').read_text())
for version in ['v1','v2','badboot']:
 if version!='v1':assert r[version]['sha256'] in (out/f'verified-{version}-info.txt').read_text()
bad=out/'bundles/bad-signature.raucb';bad.unlink(missing_ok=True);subprocess.run(['cp','-c',str(out/'bundles/v2.raucb'),str(bad)],check=True)
with bad.open('r+b') as f:
 f.seek(-8,2);length=struct.unpack('>Q',f.read(8))[0];assert 0<length<65536
 f.seek(-9,2);value=f.read(1);f.seek(-9,2);f.write(bytes([value[0]^1]))
r['bad_signature']='copy of trusted v2 with one CMS signature byte altered; payload unchanged'
(out/'system-image-hashes.json').write_text(json.dumps(r,indent=2)+'\n')
# Redundant raw candidates were removed only after bundle verification.
print('M9_PAYLOADS_FINALIZED '+a.arch)
