"""Compare the baseline rescue tools with the verified engineering binaries."""
import json
import runpy
import sys
import tempfile
from pathlib import Path

scripts=Path(__file__).resolve().parent
s=runpy.run_path(str(scripts/'storage-profile-rescue.py'))

def measure(arch):
    folder='signed-rescue-2' if arch=='amd64' else 'signed-rescue-4'
    base=json.loads((s['h']['evidence']/arch/folder/'standalone.json').read_bytes())
    log=s['reports']/f'{arch}-size.log'
    with tempfile.TemporaryDirectory(dir=s['bulk']) as tmp:
        q=s['Guest'](arch,Path(base['file']),log,Path(tmp),readonly=True)
        try:
            s['prompt'](q)
            s['check'](q,'for tool in zuno-install zuno-provision-core zuno-rescue; do '
                       'printf "BASELINE_TOOL %s %s\\n" "$tool" "$(stat -c %s /usr/bin/$tool)"; done')
            q.shutdown('poweroff -f')
        finally:q.close()
    import re
    before={name:int(size) for name,size in re.findall(r'BASELINE_TOOL (zuno-[a-z-]+) (\d+)',log.read_text(errors='replace'))}
    if len(before)!=3:raise ValueError('Missing baseline tools')
    new=s['bulk']/'build-r1/bin'/arch
    after={name:(new/name).stat().st_size for name in before}
    proof=dict(architecture=arch,baseline=before,candidate=after,delta_bytes=sum(after.values())-sum(before.values()))
    (s['reports']/f'{arch}-tool-sizes.json').write_text(json.dumps(proof,indent=2)+'\n')

if __name__=='__main__':measure(sys.argv[1])
