#!/usr/bin/env python3
"""Sequence known QEMU cases and wait for independent Linux disk audits."""
import subprocess,time,json
from pathlib import Path
cases=[('arm64','failed-boot'),('arm64','interrupted'),('amd64','bad-signature'),('amd64','wrong-arch'),('amd64','valid'),('amd64','failed-boot'),('amd64','interrupted')]
for index,(arch,case) in enumerate(cases):
 label=arch+'-'+case;out=Path('evidence/m9')
 if index:
  subprocess.run(['python3','scripts/test_m9.py',arch,case,label],check=True)
 end=time.monotonic()+600
 while not (out/(label+'.audit-done')).exists():
  assert not (out/(label+'.audit-failed')).exists(),'Independent audit failed: '+label
  assert time.monotonic()<end,'Timed out: '+label
  time.sleep(1)
 assert json.loads((out/(label+'-audit.json')).read_text())['result']=='verified'
 Path(f'build/m9-{arch}/{case}.img').unlink()
 print('AUDITED_AND_DISPOSABLE_CASE_REMOVED',label,flush=True)
