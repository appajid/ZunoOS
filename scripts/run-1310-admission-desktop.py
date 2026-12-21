"""Check the installed signed slot, 2x desktop, authorization and suspend on a QA overlay."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import tempfile

scripts = Path(__file__).resolve().parent
repo = scripts.parent
qa = runpy.run_path(str(scripts/'test-third-party-apk.py'))
desktop = qa['DESKTOP']
auth = runpy.run_path(str(scripts/'run-rc2-authorization.py'))
rescue = runpy.run_path(str(scripts/'prepare-1310-admission-rescue.py'))


def run(arch, attempt):
    root, digest, signed = rescue['authenticate'](arch)
    out = rescue['evidence']/arch/f'desktop-{attempt}'
    build = rescue['build']
    source = rescue['update']/arch/'stage-notepad-accepted.json'
    receipt = json.loads(source.read_bytes())
    if receipt['installed_root_sha256'] != digest or receipt['bundle_sha256'] != signed['bundle_sha256']:
        raise ValueError('Stage receipt differs from signed root')
    base = rescue['update']/'artifacts'/arch/receipt['disk']
    with tempfile.TemporaryDirectory(dir=rescue['bulk'],prefix=arch+'-desktop-') as name:
        work = Path(name)
        share = work/'probes'
        share.mkdir()
        shutil.copy2(repo/'tests/alpha-session/authorize-rc2.sh', share)
        shutil.copy2(build/f'a23-r1-{arch}/tools-v10/probe', share)
        arm = arch == 'arm64'
        dtb = None
        if arm:
            dtb = work/'wake.dtb'
            runpy.run_path(str(scripts/'prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
        checks, suspend, steps, power = auth['session_checks'](arch, out, True, arm)

        def exercise(phase,q,log,action,wait,login,capture,send,type_text):
            if phase == 'greeter':
                wait('root@zunoos:/#')
                action('INTAKE_READY', lambda: send("stty -echo; echo INTAKE_''READY"))
                cmd = qa['serial_command'](log,send,q.process)
                if not (cmd('cat /usr/lib/zunoos/system-version')=='1.3.10' and
                        cmd(f'head -c {root.stat().st_size} /dev/vda5 | sha256sum', timeout=360).split()[0]==digest):
                    raise ValueError('Live slot identity differs from authenticated manifest')
                inventory = cmd("""awk '/^Package: / {p=$2} /^Version: / {v=$2} /^Status: / {s=$0} /^$/ {if(s=="Status: install ok installed") print p, v; p=v=s=""} END {if(s=="Status: install ok installed")print p,v}' /var/lib/dpkg/status | sort""",timeout=120)
                if not inventory or 'systemd ' not in inventory:
                    raise ValueError('Installed package database unavailable')
                (out/'installed-packages.txt').write_text(inventory+'\n')
                (out/'copyright-files.txt').write_text(cmd("find /usr/share/doc -name copyright | sort")+'\n')
            checks(phase,q,log,action,wait,login,capture,send,type_text)

        desktop['run'](arch,base,work/'run.qcow2',out,authorization=exercise,exercise=suspend,
                       qa_share=share,image_format='qcow2',arm_wake_dtb=dtb,expected_slot='B',
                       gpu_size=(2048,1536),shutdown_via_console=True)
    runtime = json.loads((out/'runtime.json').read_bytes())
    required = ['resumed_from_kernel_suspend','locked_before_suspend_entry','guard_acknowledged','wrong_password_after_suspend']
    if not all(power.get(k) for k in required):
        raise ValueError('Incomplete suspend/authorization run')
    result = dict(architecture=arch, version='1.3.10', root_sha256=digest, signed_update=signed,
                  slot='B', qa_boot=True, authorization_checks=steps, suspend=power,
                  serial_sha256=runtime['serial_sha256'], package_inventory_sha256=desktop['sha'](out/'installed-packages.txt'),
                  copyright_paths_sha256=desktop['sha'](out/'copyright-files.txt'))
    (out/'verification.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('attempt',type=int)
    run(**vars(p.parse_args()))
