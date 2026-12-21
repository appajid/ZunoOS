"""Run one fixed profile prospectively. Any miss ends this series."""
import json
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

script=Path(__file__).resolve().with_name('test-a4-app-performance.py')
out=script.parents[1]/'build/a4-notepad-cold-r7'
profile=sys.argv[1]
for trial in range(1,5):
    folder=out/'amd64'/profile/f'boot-{trial}'
    with (out/f'{profile}-{trial}.log').open('x') as log:
        subprocess.run([sys.executable,str(script),'amd64','notepad',str(trial),'--cold-series','7',
                        '--notepad-cold-profile',profile],stdout=log,stderr=subprocess.STDOUT,check=True)
    run=json.loads((folder/'receipt.json').read_bytes())
    controls={n.get('content-desc') for n in ElementTree.parse(folder/'reopened-note.xml').iter('node')
              if n.get('package')=='com.farmerbb.notepad'}
    elapsed=run['measurements']['cold']['click_to_visible_s']
    print(profile,trial,elapsed,flush=True)
    if elapsed>=82.68 or not run['reopened']['note_verified_in_reopened_app'] or not {'Close','Maximize','Minimize'}<=controls:
        break
