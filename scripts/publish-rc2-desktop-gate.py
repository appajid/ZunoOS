"""Publish the failed signed-candidate decision and the separate engineering tests."""
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil
import tempfile

from PIL import Image
from release_readiness import evaluate

ROOT = Path(__file__).resolve().parents[1]
RELEASES = Path('/Volumes/Macintosh HD2/ZunoOS/releases')
PREFIX = 'Managed-Alpha-1.3.1-QEMU-RC2-R2'
PREVIOUS = RELEASES / (PREFIX + '-Installation-Recovery-Gate')
DEST = RELEASES / (PREFIX + '-Desktop-Accessibility-Gate')
ENG = RELEASES / (PREFIX + '-Desktop-Fix-Engineering')
EVIDENCE = ROOT / 'evidence'
AUTH = runpy.run_path(str(ROOT / 'scripts/run-rc2-authorization.py'))
sha = AUTH['sha']
REPORT = 'Managed-Alpha-RC2-R2-Desktop-Accessibility-Results.txt'


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2) + '\n')


def focus(path):
    def luminance(pixel):
        rgb = [x / 255 for x in pixel]
        linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
        return sum(v * k for v, k in zip(linear, (.2126, .7152, .0722))) + .05

    with Image.open(path) as image:
        pixels = [image.getpixel((825, y)) for y in (172, 173, 174, 175)]
    assert pixels[1] == pixels[2]
    ring = luminance(pixels[1])
    ratios = [max(ring, v) / min(ring, v) for v in map(luminance, (pixels[0], pixels[3]))]
    assert min(ratios) >= 3
    return {'sample_x':825, 'sample_y':[172,173,174,175], 'rgb':pixels,
            'contrast_outer_inner':[round(v, 2) for v in ratios]}


def collect(stage, arch, signed):
    fixed = ENG / arch / 'desktop-fix.squashfs'
    fixed_hash = sha(fixed)
    source = AUTH['VERSION']['R2'] / arch / 'managed-alpha.squashfs'
    assert signed == sha(source)
    assert fixed_hash == (fixed.parent/'root.sha256').read_text().split()[0]
    outcome = {'signed_root_sha256':signed, 'engineering_root_sha256':fixed_hash,
               'compressed_bytes':{'signed':source.stat().st_size,'engineering':fixed.stat().st_size},
               'runs':[]}
    groups = {'signed':{'desktop':2,'access':3,'input':2 if arch == 'amd64' else 1,
                        'wide':2,'hotplug':1,'double-qa':1,'double-ordinary':4},
              'engineering':{'default':3,'wide':3,'double':2}}
    for kind, cases in groups.items():
        for case, rev in cases.items():
            mode = case.split('-')[0]
            src = EVIDENCE / f'rc2-r2-desktop-r{rev}' / arch / mode
            dest = stage / kind / arch / case
            dest.mkdir(parents=True)
            serial = src/'desktop.serial.log'
            log = serial.read_text(errors='replace')
            shutil.copy2(serial, dest/serial.name)
            result = {'profile':case, 'group':kind, 'serial_sha256':sha(serial)}
            outcome['runs'].append(result)
            if case.startswith('double-'):
                assert log.index('unsupported-logical-output') < log.index('HEALTH_FAILED slot=A version=1.3.1')
                assert 'logical=2048x1536 scale=1' in log and 'GREETER_FRAME' not in log
                if case == 'double-ordinary':
                    assert 'systemd.debug_shell' not in log and 'debug-shell.service' not in log
                result['result'] = 'failed-before-login'
                continue
            gate, runtime = read(src/'gate.json'), read(src/'runtime.json')
            assert gate['root_sha256'] == signed and gate['signed_index_sha256'] == AUTH['R2_INDEX_SHA']
            assert gate['architecture'] == arch and runtime['architecture'] == arch
            assert gate['runtime_sha256'] == sha(src/'runtime.json') and runtime['serial_sha256'] == sha(serial)
            assert gate['checks'] == read(src/'checks.json')
            assert 'HEALTHY slot=A version=1.3.1' in log and 'reboot: Power down' in log
            if kind == 'engineering':
                assert gate['engineering_root_sha256'] == fixed_hash and gate['signed_candidate_result'] is False
                assert 'systemd.debug_shell' not in log and 'debug-shell.service' not in log
            for name in ('gate.json','runtime.json','checks.json'):
                shutil.copy2(src/name, dest/name)
            for name, pic in runtime['screenshots'].items():
                image = src / (name + '.png')
                assert pic['png_sha256'] == sha(image)
                with Image.open(image) as im:
                    assert im.size == (pic['width'],pic['height'])
                shutil.copy2(image, dest/image.name)
            result.update(result='passed',runtime_sha256=gate['runtime_sha256'])
            if mode in {'default','wide','double'}:
                size = {'default':(1024,768,1),'wide':(1280,800,1),'double':(2048,1536,2)}[mode]
                w, h, scale = size
                assert f'logical={w//scale}x{h//scale} scale={scale}' in log
                pic = runtime['screenshots']['scaled-settings']
                assert (pic['width'],pic['height']) == (w,h)
            if mode == 'desktop':
                assert 'FILE_READ opened=1 bytes=66 readonly=1 fd_closed=1' in log and 'mode=settings checks=9' in log
                outcome['dark_focus'] = focus(src/'settings-focus.png')
            if mode == 'access':
                for marker in ('RC2_PASSWORD_VALUE_AND_LENGTH_CONCEALED','mode=file checks=6','RC2_DESK_PASSWORD_0_END'):
                    assert marker in log
                outcome['light_focus'] = focus(src/'light-focus.png')
            if mode == 'input':
                assert 'RC2_DESK_UTF8_0_END' in log and 'DOCUMENT_OPEN bytes=50' in log
                assert all(f'ZUNO_INPUT_SELECTED id={i} saved=1' in log for i in range(6))
            if mode == 'hotplug':
                outcome['pressure'] = {'available_kib':int(re.search(r'MemAvailable:\s+(\d+) kB',log)[1]),
                                       'held_bytes':int(re.search(r'held_bytes=(\d+)',log)[1]), **gate['checks'][-1]}
    return outcome


def publish():
    assert not DEST.exists()
    media = AUTH['signed_r2_evidence']()['architectures']
    with tempfile.TemporaryDirectory(dir=RELEASES, prefix='.desktop-report-') as temp:
        stage = Path(temp)/'archive'
        stage.mkdir()
        report = {'candidate_id':'managed-alpha-1-3-1-qemu-rc2-r2','gate':'desktop-accessibility',
                  'result':'failed-on-signed-candidate','physical_arm64':'pending',
                  'signed_index_sha256':AUTH['R2_INDEX_SHA'],'public_cms_sha256':AUTH['R2_CMS_SHA'],
                  'architectures':{a:collect(stage,a,media[a]['updates']['root_sha256']) for a in ('amd64','arm64')}}
        for name in ('rc2-r2-desktop-tree-audit.log','rc2-r2-desktop-display-engineering-build.log'):
            log = EVIDENCE/name
            assert 'ALPHA_BUILD_STATUS_0' in log.read_text()
            if 'audit' in name:
                for a in media:
                    assert re.search(rf'RC2_DESKTOP_TREE_MATCH arch={a} existing=\d+ added=2',log.read_text())
            shutil.copy2(log,stage/name)
        results = stage/'desktop-accessibility-results.json'
        write(results, report)
        checklist = read(PREVIOUS/'admission-checklist.json')
        candidate = checklist['candidate_id']
        before = evaluate(checklist,PREVIOUS,'qemu-alpha',candidate)
        assert before == read(PREVIOUS/'admission-result.json')
        for row in checklist['gates']:
            if row['status'] == 'passed':
                ref = row['proof']
                assert sha(PREVIOUS/ref['path']) == ref['sha256']
                shutil.copy2(PREVIOUS/ref['path'],stage/ref['path'])
            if row['id'] == 'desktop-accessibility':
                row.update(status='failed', notes='Both signed roots fail boot health at 2048x1536. The isolated engineering fix passed three display profiles on each architecture. A new signed candidate needs qualification.',
                           evidence={'path':results.name,'sha256':sha(results)})
        after = evaluate(checklist,stage,'qemu-alpha',candidate)
        assert dict((x['gate'],x['reason']) for x in after['blockers']) == {
            **{x['gate']:x['reason'] for x in before['blockers']}, 'desktop-accessibility':'failed'}
        write(stage/'admission-result.json',after)
        write(stage/'admission-checklist.json',checklist)
        shutil.copy2(ROOT/'docs'/REPORT, stage/REPORT)
        for rel in ('scripts/publish-rc2-desktop-gate.py','scripts/run-rc2-desktop-gate.py',
                    'scripts/run-alpha-session-desktop.py','scripts/build-rc2-desktop-display-fix.sh',
                    'scripts/audit-rc2-desktop-display.sh','scripts/run-managed-alpha-builder.py',
                    'config/desktop-display/start-weston','config/desktop-display/compositor.conf',
                    'tests/rc2-desktop/password-accessibility.sh'):
            dst = stage/'source'/rel
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(ROOT/rel,dst)
        files = sorted(p for p in stage.rglob('*') if p.is_file())
        manifest = ''.join(f'{sha(p)}  {p.relative_to(stage)}\n' for p in files)
        (stage/'SHA256SUMS').write_text(manifest)
        stage.rename(DEST)
    print(DEST)


if __name__ == '__main__':
    publish()
