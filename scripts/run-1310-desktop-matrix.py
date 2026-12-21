"""Replay the desktop admission matrix on ordinary and instrumented 1.3.10 roots."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile

scripts=Path(__file__).resolve().parent
h=runpy.run_path(str(scripts/'prepare-1310-admission-rescue.py'))
gate=runpy.run_path(str(scripts/'run-rc2-desktop-gate.py'))


def run(arch,attempt,modes):
    os.umask(0o077)
    root,expected,receipt=h['authenticate'](arch)
    report=h['evidence']/arch/f'matrix-{attempt}'
    report.mkdir()
    failures=[]
    with tempfile.TemporaryDirectory(dir=h['bulk'],prefix=arch+'-matrix-') as tmp:
        base=Path(tmp)
        source=gate['V']['RC1']/arch/'fresh-installed.img'
        debug=gate['S']['seed_slots'](arch,base)
        ordinary=base/'ordinary.qcow2'
        gate['S']['overlay'](source,ordinary)
        for name,image in [('instrumented',debug),('ordinary',ordinary)]:
            stage=base/name
            stage.mkdir()
            gate['V']['write_slot_a'](source,root,image,stage)
        if arch=='arm64':
            runpy.run_path(str(scripts/'prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](base/'profile.dtb')
        probes=base/'probes'
        probes.mkdir()
        # The guest's unprivileged desktop and isolated app accounts run these read-only probes.
        probes.chmod(0o755)
        for name in ['m110-a11y-gui','m110-a11y-denied']:
            shutil.copy2(h['build']/f'm10.10-final-{arch}'/name,probes)
        shutil.copy2(scripts.parent/'tests/rc2-desktop/password-accessibility.sh',probes)
        for probe in probes.iterdir():
            probe.chmod(0o555)
        for mode in modes:
            case=base/mode
            case.mkdir()
            normal=mode in ('default','wide','double')
            out=report/mode
            try:
                gate['run_profile'](arch,mode,base,case,ordinary if normal else debug,out,
                    dict(root_sha256=expected,update_cms_sha256=receipt['cms_sha256'],qa_boot=not normal),'1.3.10')
                log=(out/'desktop.serial.log').read_bytes()
                if b'ZUNO_M9 HEALTHY slot=A version=1.3.10 ' not in log or (normal and b'debug-shell.service' in log):
                    raise ValueError('Unexpected version or boot diagnostics')
            except (OSError, RuntimeError, ValueError, TimeoutError, AssertionError) as exc:
                failures.append(dict(mode=mode,error=str(exc)))
                print(arch,mode,'FAILED',repr(exc),flush=True)
            else:
                print(arch,mode,'PASS',flush=True)
    (report/'matrix.json').write_text(json.dumps(dict(architecture=arch,root_sha256=expected,
            attempted=modes,failures=failures),indent=2)+'\n')
    if failures:
        raise SystemExit(1)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('attempt',type=int)
    p.add_argument('modes',nargs='+',choices=gate['MODES'])
    run(**vars(p.parse_args()))
