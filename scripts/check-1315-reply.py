"""Run the pending installer fix from /run only on a private 1.3.15 test guest."""
from pathlib import Path
import os
import runpy
import sys

scripts=Path(__file__).resolve().parent
case=runpy.run_path(str(scripts/'check-1315-startup.py'))
qa=runpy.run_path(str(scripts/'check-1314-apk-registration.py'))
control=runpy.run_path(str(scripts/'check-1312-r2-pressure.py'))


def run(arch):
    os.umask(0o077)
    case['setup'](arch)
    folder=case['disks']/arch
    out=case['logs']/arch
    name='observer-base' if arch=='amd64' else 'reply-base'
    source=case['bulk']/arch/'assemble/preview.qcow2'
    if not (folder/(name+'.qcow2')).exists():
        control['prepare'](arch,folder,out/name,source,qa['gate']['release'])
    case['retry']['check_parent'](folder/(name+'.qcow2'),source)
    case['require']('reboot: Power down' in (out/name/'instrument.log').read_text(errors='replace'),'Fixture ready')
    helper=scripts.parent/'config/app-profiles/android-app'
    data=helper.read_bytes()
    def setup(g):
        qa['setup_candidate'](g,'candidate',data)
        (out/'reply-1'/'helper.sha256').write_text(case['sha'](helper)+'\n')
    case['fresh']['run'](arch,'reply-1',location=(case['disks'],case['logs']),initial_parent=name,setup=setup)


if __name__=='__main__':
    run(sys.argv[1])
