"""Verify and archive R3 update, independent rescue, and graphical QEMU results."""
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
common = runpy.run_path(str(ROOT/'scripts/publish-rc2-signed.py'))
sha, require, load = (common[key] for key in ('file_sha','require','load'))
HD2 = common['HD2']
BUILD = HD2/'build/managed-alpha-rc2-r3'
QA = BUILD/'signed-qa'
PREFIX = 'Managed-Alpha-1.3.1-QEMU-RC2-R3'
KIT = HD2/'releases'/(PREFIX+'-Offline-Signing')
DEST = HD2/'releases'/(PREFIX+'-Signed-Verified')
PUBLIC = HD2/'managed-alpha-rc2-r3-public-signatures'
REQUEST = 'dd6750b00e2ee25b4d716f93f42c1b0ec9eb3de9209ecd00769ed4d5c1d583cf'
REPORT = 'Managed-Alpha-RC2-R3-Signed-QEMU-Results.txt'


def verify_desktop(arch):
    directory = QA/arch/'updates/installed-desktop'
    runtime = load(directory/'runtime.json')
    log = directory/'desktop.serial.log'
    require(runtime['serial_sha256'] == sha(log) and runtime['architecture'] == arch
            and runtime['slot'] == 'A' and runtime['guest_memory_mib'] == 1024, 'Desktop identity mismatch')
    trace = log.read_bytes()
    for marker in (b'HEALTHY slot=A version=1.3.1', b'logical=1024x768 scale=2', b'AUTH_DENIED',
                   b'LOGIN_ACTIVE', b'DOCUMENT_OPEN bytes=16', b'LOCK_MAPPED', b'CLEANUP_COMPLETE',
                   b'role=settings width=1024 height=768 maximized=1', b'reboot: Power down'):
        require(marker in trace, f'{arch} missing installed desktop checkpoint {marker!r}')
    files = [log,directory/'runtime.json']
    screens = runtime['screenshots']
    require(set(screens) == {'greeter','desktop','recovered-note','scaled-settings'}, 'Incomplete scanout set')
    for name, info in screens.items():
        image = directory/(name+'.png')
        require(sha(image) == info['png_sha256'], 'Screenshot digest mismatch')
        with Image.open(image) as im:
            require(im.size == (info['width'], info['height']) == (2048,1536), 'Scanout dimensions differ')
            im.verify()
        files.append(image)
    return {'qemu_version':runtime['qemu_version'], 'guest_memory_mib':1024,'slot':'A',
            'boot_profile':'post-update diagnostic boot partition','scale':2,
            'physical_pixels':[2048,1536],'logical_pixels':[1024,768],
            'serial_sha256':sha(log),'screenshots':screens}, files


def publish():
    require(not DEST.exists() and sha(KIT/'signing-request.json') == REQUEST, 'Archive exists or request differs')
    request, preflight = (load(KIT/name) for name in ('signing-request.json','verified-results.json'))
    require(preflight['request_sha256'] == REQUEST,'Unexpected preflight')
    signatures = {p.name:sha(p) for p in PUBLIC.iterdir()}
    require(set(signatures) == {f'{a}-{r}.cms' for a in ('amd64','arm64') for r in ('update','rescue')},
            'Unexpected public signature set')
    records, evidence = {}, []
    for arch in ('amd64','arm64'):
        record, logs, _ = common['check_logs'](QA,arch,request,preflight,'r3',signatures)
        for item in record['artifacts']:
            require(sha(Path(item['path'])) == item['sha256'], 'Media read-back mismatch')
        desktop, captures = verify_desktop(arch)
        bootlog = QA/arch/'rescue/ordinary-2x.serial.log'
        trace = bootlog.read_bytes()
        require(all(marker in trace for marker in (b'logical=1024x768 scale=2',b'GREETER_FRAME',
                b'GRUB_SELECT slot=A',b'HEALTHY slot=A version=1.3.1',b'M12_ENCRYPTED_STATE_UNLOCKED'))
                and b'debug-shell.service' not in trace, 'Ordinary boot evidence incomplete')
        require(b'R3_FRESH_EXPORT_VERIFIED' in (QA/arch/'rescue/signed-rescue.serial.log').read_bytes(),
                'Missing full installed-disk read-back')
        record.update(installed_desktop=desktop, ordinary_rescue_install={
            'serial_sha256':sha(bootlog),'boot_slot':'A','unlock':'recovery key','scale':2,
            'graphical_greeter':True,'normal_boot_partition':True})
        records[arch] = record
        evidence.extend(logs+captures+[bootlog])
    with tempfile.TemporaryDirectory(dir=BUILD,prefix='.signed-results-') as tmp:
        stage = Path(tmp)/'archive'
        stage.mkdir()
        for p in evidence:
            target = stage/'evidence'/p.relative_to(QA)
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(p,target)
        shutil.copy2(BUILD/'sealing.log',stage/'evidence/sealing.log')
        for name in list(request['inputs']) + ['signing-request.json']:
            p = KIT/name
            require(sha(p) == request['inputs'].get(name,REQUEST), 'Reviewed input changed')
            shutil.copy2(p,stage/name)
        shutil.copytree(PUBLIC,stage/'public-signatures')
        results = {'status':'signed A/B, rescue and 2x desktop verified in QEMU','candidate':'rc2',
                   'revision':'r3','request_sha256':REQUEST,'signatures':signatures,'architectures':records,
                   'physical_arm64':'pending','release_index':'pending','alpha_admission':'pending'}
        (stage/'verified-results.json').write_text(json.dumps(results,indent=2)+'\n')
        shutil.copy2(ROOT/'docs'/REPORT,stage/REPORT)
        files = sorted(p for p in stage.rglob('*') if p.is_file())
        (stage/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(stage)}\n' for p in files))
        subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=stage,check=True)
        stage.rename(DEST)
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=DEST,check=True)
    print(DEST)


if __name__ == '__main__':
    publish()
