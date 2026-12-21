"""Boot the staged R3 slot A on an ordinary disk at the previously failing size."""
import argparse
import json
import os
from pathlib import Path
import runpy
import tempfile

ROOT = Path(__file__).resolve().parents[1]
version = runpy.run_path(str(ROOT/'scripts/run-rc2-version.py'))
desktop = version['DESKTOP']
sha = desktop['sha']


def check_scaled_settings(qmp, log, action, wait, login, capture):
    wait('logical=1024x768 scale=2')
    action('role=settings width=800 height=680 maximized=0 activated=1',
           lambda: desktop['chord'](qmp, 'ctrl', '2'))
    action('role=settings width=1024 height=768 maximized=1', lambda: qmp.key('f10'))
    capture('scaled-settings')
    action('role=launcher', lambda: qmp.key('esc'))


def verify(arch):
    work = ROOT/'build/managed-alpha-rc2-r3'/arch
    output = work/'desktop-preflight'
    root = work/'managed-alpha.squashfs'
    digest = sha(root)
    assert digest == (work/'expected-root.txt').read_text().split()[0]
    source = version['RC1']/arch/'fresh-installed.img'
    with tempfile.TemporaryDirectory(dir=work, prefix='.preflight-') as temp:
        stage = Path(temp)
        image = stage/'ordinary.qcow2'
        version['SIGNED']['overlay'](source, image)
        version['write_slot_a'](source, root, image, stage)
        image.chmod(0o400)
        dtb = None
        if arch == 'arm64':
            dtb = stage/'profile.dtb'
            runpy.run_path(str(ROOT/'scripts/prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
        desktop['run'](arch, image, stage/'desktop.qcow2', output, exercise=check_scaled_settings,
                       image_format='qcow2', arm_wake_dtb=dtb, gpu_size=(2048,1536))
    serial = output/'desktop.serial.log'
    runtime = json.loads((output/'runtime.json').read_bytes())
    assert sha(serial) == runtime['serial_sha256']
    assert b'debug-shell.service' not in serial.read_bytes()
    assert b'HEALTHY slot=A version=1.3.1 ' in serial.read_bytes()
    pic = runtime['screenshots']['scaled-settings']
    assert (pic['width'],pic['height']) == (2048,1536) and pic['png_sha256'] == sha(output/'scaled-settings.png')
    (output/'preflight.json').write_text(json.dumps({
        'revision':'r3','architecture':arch,'root_sha256':digest,'serial_sha256':sha(serial),
        'screen_sha256':pic['png_sha256'],'physical_pixels':[2048,1536],'logical_pixels':[1024,768],
        'scale':2,'production_signed':False,'physical_arm64':'pending'},indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    os.umask(0o077)
    verify(parser.parse_args().arch)
