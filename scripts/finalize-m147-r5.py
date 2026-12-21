from pathlib import Path
import subprocess,time,json
E=Path('evidence/m14.7-r5')
while not (E/'host-final-readback.exit').exists():time.sleep(3)
assert (E/'host-final-readback.exit').read_text().strip()=='0'
assert (E/'compiler-container-check.exit').read_text().strip()=='0'
commands=[['python3','scripts/accept-m147-r5.py'],['python3','scripts/report-m147-r5.py'],['python3','scripts/close-m147-r5-docs.py'],['python3','scripts/start-storage-builder.py','--check-storage'],['python3','scripts/publish-m147-r5.py']]
for command in commands:
 print('FINALIZING',command[-1],flush=True);subprocess.run(command,check=True)
p=json.loads((E/'publication-verification.json').read_text());assert p['result']=='verified'
(E/'finalization.exit').write_text('0\n');print('M147_FINALIZATION_PASS',flush=True)
