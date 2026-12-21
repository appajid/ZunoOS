#!/usr/bin/env python3
"""Publish the checked RC2 version-correction signing inputs to Macintosh HD2."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = runpy.run_path(str(ROOT/'scripts/publish-rc2-signing-kit.py'))
HD2 = TOOLS['HD2']
R2 = HD2/'build/managed-alpha-rc2-r2'
PREVIOUS = TOOLS['PACKET']
DEST = PREVIOUS.with_name('Managed-Alpha-1.3.1-QEMU-RC2-R2-Offline-Signing')
OUTPUT = HD2/'managed-alpha-rc2-r2-public-signatures'
REPORT = 'Managed-Alpha-RC2-Version-Correction-Results.txt'
PRIOR_REQUEST = '72bdaa93eea656fa7bc9a8f7927175c5be6ed99589581d17887ee39d86c4b050'
sha = TOOLS['sha']
load = TOOLS['load']
require = TOOLS['require']


def check(arch, old, desktop, rescue, log):
    work = R2/arch
    desktop = desktop/arch
    rescue = rescue/arch
    previous = old['architectures'][arch]['authorization']['rc2_root_sha256']
    root = (work/'expected-root.txt').read_text().split()[0]
    require((work/'expected-original-root.txt').read_text().split()[0] == previous and root != previous,
            f'{arch} corrected root identity')
    require((work/'changed-root-files.txt').read_text() == 'usr/lib/zunoos/system-version\n'
            and f'ALPHA_RC2_VERSION_ROOT_READY {arch}'.encode() in log
            and f'ALPHA_RC2_SIGNING_INPUTS_READY {arch}'.encode() in log
            and b'\rALPHA_BUILD_STATUS_0\r\n' in log, f'{arch} source and builder checks')
    boot = load(desktop/'version.json')
    runtime = load(desktop/'runtime.json')
    require(boot['architecture'] == arch and boot['runtime_version'] == '1.3.1'
            and boot['root_sha256'] == root and boot['ordinary_boot']
            and boot['serial_sha256'] == runtime['serial_sha256'] == sha(desktop/'desktop.serial.log')
            and boot['system_screenshot_sha256'] == sha(desktop/'system.png')
            and boot['physical_arm64'] == 'pending', f'{arch} ordinary boot evidence')
    require(all(marker in (desktop/'desktop.serial.log').read_bytes() for marker in (
        b'ZUNO_M9 HEALTHY slot=A version=1.3.1 ', b'ZUNO_M148 SYSTEM_SNAPSHOT valid=1', b'reboot: Power down',
    )), f'{arch} System version workflow')
    rescue_check = load(rescue/'unsigned-rescue.json')
    require(rescue_check['architecture'] == arch and rescue_check['revision'] == 'r2'
            and rescue_check['template_slot_version'] == '1.3.1' and rescue_check['readonly']
            and rescue_check['unsigned_provisioning'] == 'refused'
            and rescue_check['serial_sha256'] == sha(rescue/'unsigned-rescue.serial.log')
            and rescue_check['physical_arm64'] == 'pending', f'{arch} corrected rescue evidence')
    require(all(marker in (rescue/'unsigned-rescue.serial.log').read_bytes() for marker in (
        b'RC2_RESCUE_SLOT_4_VERSION=1.3.1', b'RC2_RESCUE_SLOT_5_VERSION=1.3.1',
        b'ZUNO_TRUST REFUSED file-open', b'RC2_RESCUE_UNSIGNED_EXIT=2',
    )), f'{arch} corrected rescue checks')
    slots = load(work/'template-verification.json')
    size = (work/'managed-alpha.squashfs').stat().st_size
    old_size = (R2.with_name('managed-alpha-rc2-r1')/arch/'managed-alpha.squashfs').stat().st_size
    require(set(slots) == {'ordinary-a', 'ordinary-b'}
            and all(item == {'root_sha256': root, 'root_bytes': size, 'unused_tail_zero': True}
                    for item in slots.values()), f'{arch} template slot hashes')
    manifest = (work/'update-manifest.raucm').read_text().splitlines()
    require({f'compatible=zunoos-managed-alpha-{arch}-update', 'version=1.3.1', 'format=verity',
             f'sha256={root}', f'size={size}', 'filename=rootfs.squashfs'} <= set(manifest),
            f'{arch} manifest does not describe the corrected root')
    require((work/'rescue-template-pin.txt').read_text()
            == f"ZUNO_RESCUE_PIN_V1\n{arch} {rescue_check['template_sha256']}\n",
            f'{arch} template pin differs from the rescue preflight')
    require(old_size == size, f'{arch} unexpected change in compressed root size')
    return {'ordinary_boot': boot, 'rescue_preflight': rescue_check, 'template_slots': slots,
            'compressed_root_bytes': size,
            'construction_bundle_sha256': sha(work/'construction.raucb'), 'prior_root_sha256': previous}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--desktop', type=Path, required=True)
    parser.add_argument('--rescue', type=Path, required=True)
    args = parser.parse_args()
    require(not DEST.exists() and not OUTPUT.exists(), 'Expected unused RC2 R2 packet and signature output')
    require(sha(PREVIOUS/'signing-request.json') == PRIOR_REQUEST, 'Prior signing request differs')
    previous = load(PREVIOUS/'verified-results.json')
    require(previous['request_sha256'] == PRIOR_REQUEST, 'Prior qualification differs')
    enrollment, pins = TOOLS['trusted_enrollment']()
    logs = {arch: ROOT/f'evidence/managed-alpha-rc2-r2-{arch}-build.log' for arch in ('amd64', 'arm64')}
    results = {arch: check(arch, previous, args.desktop, args.rescue, log.read_bytes())
               for arch, log in logs.items()}
    report = """ZunoOS Managed Alpha 1.3.1 RC2 revision 2
Version label correction and signing preflight
25 November 2026

Runtime version
---------------
The corrected system-version file reports 1.3.1 in place of 1.3.0. A
read-only comparison of the old and corrected SquashFS trees matched their
other file contents. On both x86-64 and ARM64 QEMU, the corrected Root A
booted, reported 1.3.1 in its health log and System details, and passed
ordinary graphical login, saved-note preview, lock/unlock, logout cleanup
and shutdown. The sleep guard bytes and unit also carried forward in the
compared trees. The compressed root sizes matched the first revision on
both architectures. The desktop test harness needed a private overlay
permission correction before the guests were run.

Media preparation
-----------------
Each new RAUC verity manifest binds the corrected 1.3.1 root. Both slots of
each rescue template matched the new root hashes. Both unsigned rescue
images booted read-only in QEMU. Each read 1.3.1 from both embedded slot
roots and refused provisioning while the new rescue signature was absent.

Signing
-------
The four new inputs supersede the first RC2 request. The previous signed
media and verification archive are retained for traceability. The new
update manifests and rescue pins await their separate offline signatures.
Positive signed A/B and rescue qualification for this revision, the
release-index signature and the final Alpha review remain pending.
Physical ARM64 testing remains pending.
"""
    request = {
        'channel': 'managed-alpha', 'purpose': 'managed-alpha-qemu-candidate',
        'enrollment_manifest_sha256': enrollment, 'leaf_der_sha256': pins,
        'inputs': {}, 'scope': 'Managed Alpha 1.3.1 QEMU RC2 revision 2, corrected payload version',
        'supersedes_request_sha256': PRIOR_REQUEST,
    }
    with tempfile.TemporaryDirectory(prefix='.zuno-rc2-r2-', dir=DEST.parent) as temporary:
        stage = Path(temporary)/'packet'
        stage.mkdir(mode=0o700)
        for arch, log in logs.items():
            for name in ('update-manifest.raucm', 'rescue-template-pin.txt'):
                output = stage/f'{arch}-{name}'
                shutil.copy2(R2/arch/name, output)
                request['inputs'][output.name] = sha(output)
                require(sha(PREVIOUS/output.name) != sha(output), f'{output.name} still matches R1')
            record_path = stage/'evidence'/arch
            record_path.mkdir(parents=True)
            for path in (log, R2/arch/'template-verification.json', R2/arch/'changed-root-files.txt',
                         args.desktop/arch/'desktop.serial.log', args.desktop/arch/'version.json',
                         args.desktop/arch/'system.png', args.desktop/arch/'runtime.json',
                         args.rescue/arch/'unsigned-rescue.serial.log', args.rescue/arch/'unsigned-rescue.json'):
                shutil.copy2(path, record_path/path.name)
                require(sha(record_path/path.name) == sha(path), f'Failed readback for {path.name}')
        shutil.copy2(ROOT/'scripts/sign-managed-alpha-offline.py', stage/'sign-managed-alpha-offline.py')
        (stage/'signing-request.json').write_text(json.dumps(request, indent=2) + '\n')
        fingerprint = sha(stage/'signing-request.json')
        (stage/'Offline-Signing-Instructions.txt').write_text(
            TOOLS['instructions'](fingerprint, DEST, OUTPUT, ' revision 2'))
        (stage/REPORT).write_text(report)
        (stage/'verified-results.json').write_text(json.dumps({
            'status': 'corrected version verified, offline signing ready', 'runtime_version': '1.3.1',
            'request_sha256': fingerprint, 'supersedes_request_sha256': PRIOR_REQUEST,
            'architectures': results, 'production_signatures': 'pending', 'physical_arm64': 'pending',
        }, indent=2) + '\n')
        members = sorted(path for path in stage.rglob('*') if path.is_file())
        (stage/'SHA256SUMS').write_text(''.join(f'{sha(path)}  {path.relative_to(stage)}\n' for path in members))
        stage.rename(DEST)
    subprocess.run(['/usr/bin/shasum', '-a', '256', '-c', 'SHA256SUMS'], cwd=DEST, check=True)
    (ROOT/'docs'/REPORT).write_text(report)
    print(f'{fingerprint}  {DEST/"signing-request.json"}')


if __name__ == '__main__':
    main()
