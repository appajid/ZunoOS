#!/bin/bash
set -eu
E=evidence/m13-r4;mkdir "$E"
until [ -f evidence/m13-r3/amd64-runtime.exit ];do sleep 5;done
python3 - <<'PY'
from pathlib import Path
import subprocess,shutil
old=Path('build/m13-r3-amd64').resolve();d=Path('build').resolve()/'m13-r4-amd64';d.mkdir()
subprocess.run(['cp','-c',str(old/'runtime.img'),str(d/'reliability.img')],check=True);shutil.copytree(old/'tools',d/'tools')
Path('evidence/m13-r4/amd64-prepare.exit').write_text('0\n')
Path('evidence/m13-r4/provenance.txt').write_text('Supplemental suspend run from clean stopped R3 third-boot state. Corrects false-negative CAP parser: journal timestamp intervened after M13_MEM_SLEEP=. No production bytes changed.\n')
PY
M13_PROFILE=m13-r4 python3 scripts/test_m13_suspend.py amd64 > "$E/amd64-runner.log" 2>&1
