#!/usr/bin/env python3
"""Bounded compiler guest storage/share verification; no private key contents logged."""
import json,hashlib,os,subprocess,sys
from pathlib import Path
repo=Path('/mnt/zuno');cfg=json.loads((repo/'config/storage.local.json').read_text());storage=Path(cfg['storage_root']);private=Path(cfg['private_root']);hostrepo=Path(cfg['source_repo'])
for p in [repo,storage,private,hostrepo]:
 kind=subprocess.check_output(['findmnt','-n','-o','FSTYPE','--target',str(p)],text=True).strip();assert kind=='9p',(str(p),kind)
assert (repo/'README.md').read_bytes()==(hostrepo/'README.md').read_bytes()
keypath=repo/'build/m9-keys';assert keypath.resolve()==private/'m9-keys'
assert hashlib.sha256((keypath/'trusted.cert.pem').read_bytes()).digest()==hashlib.sha256((private/'m9-keys/trusted.cert.pem').read_bytes()).digest()
assert (private.stat().st_mode&0o077)==0
probe=storage/'probes';probe.mkdir(mode=0o700,exist_ok=True);data=b'ZUNO_STORAGE_GUEST_READBACK_V1\n'
with (probe/'guest-check.bin').open('wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
assert (probe/'guest-check.bin').read_bytes()==data
if '--final' in sys.argv:
 for n in ['m9-arm64','m9-amd64','m10-preview-arm64','m10-preview-amd64']:assert (repo/'build'/n).resolve().is_relative_to(storage/'build')
print('GUEST_SOURCE_STORAGE_PRIVATE_SHARES_VERIFIED')
print('GUEST_WRITE_READBACK_VERIFIED')
