#!/usr/bin/env python3
"""Qualify ARM64 s2idle against the RC2 revision 2 root with a real wake source."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
AUTH = runpy.run_path(str(ROOT/'scripts/run-rc2-authorization.py'))
DESKTOP, SLEEP, VERSION, SIGNED, sha = (AUTH[k] for k in ('DESKTOP', 'SLEEP', 'VERSION', 'SIGNED', 'sha'))


def gpio_device_tree(destination):
    subprocess.run([
        'qemu-system-aarch64', '-machine', f'virt,acpi=off,dumpdtb={destination}',
        '-accel', 'hvf', '-cpu', 'host', '-m', '1024', '-smp', '2', '-nic', 'none',
        '-display', 'none', '-vga', 'none', '-monitor', 'none', '-serial', 'null',
    ], check=True)
    subprocess.run(['fdtput', str(destination), '/gpio-keys/poweroff', 'wakeup-source'], check=True)


def run(private, output, wake_device, boot_inputs):
    arch = 'arm64'
    media = AUTH['signed_r2_evidence']()
    root_sha = media['architectures'][arch]['updates']['root_sha256']
    payload = VERSION['R2']/arch/'managed-alpha.squashfs'
    source = VERSION['RC1']/arch/'fresh-installed.img'
    prior_index = AUTH['RC1']/'release-index.json'
    prior_proof = AUTH['RC1']/'evidence/exact-candidate-qemu.json'
    assert sha(prior_index) == SLEEP['INDEX_SHA256']
    proof_row = next(row for row in json.loads(prior_index.read_bytes())['artifacts']
                     if row['path'] == 'evidence/exact-candidate-qemu.json')
    assert sha(prior_proof) == proof_row['sha256']
    base_sha = json.loads(prior_proof.read_bytes())['architectures'][arch]['rescue']['fresh_installed_sha256']
    assert sha(source) == base_sha and sha(payload) == root_sha
    cycles = []
    machine = {}
    rtc_wake = wake_device in ('rtc', 'uefi-rtc')

    def authorization(phase, qmp, log, action, wait, login, capture, send, type_text):
        if phase == 'greeter':
            wait('root@zunoos:/#')
            action('ZUNO_ARM_WAKE_SETUP_READY', lambda: send(
                "stty -echo && mkdir -m 700 /run/zuno-arm-wake /run/rc2-qa && "
                "mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /run/rc2-qa && "
                "cp /run/rc2-qa/arm64-wake.sh /run/zuno-arm-wake/probe && "
                "umount /run/rc2-qa && printf '\nZUNO_ARM_WAKE_''SETUP_READY\n'"
            ))
            return
        machine.update(qmp.execute('query-current-machine'))

        def probe(step):
            marker = f'ZUNO_ARM_WAKE_{step}_READY'
            count = log.count(marker.encode())
            send(f'sh /run/zuno-arm-wake/probe {step}')
            wait(marker, count + 1, timeout=20)

        probe('prepare')
        if wake_device == 'uefi-rtc':
            probe('uefi')
        probe('rtc' if rtc_wake else wake_device)
        for attempt in (1, 2):
            probe('begin')
            SLEEP['select_suspend'](qmp, action)
            if rtc_wake:
                probe('rtc-alarm')
            start = len(log)
            action('ZUNO_DESKTOP CONTROL_REQUEST page=5', lambda: qmp.key('ret'))
            wait('PM: suspend entry (s2idle)', bytes(log[:start]).count(b'PM: suspend entry (s2idle)') + 1,
                 timeout=25)
            time.sleep(3)
            sleeping = bytes(log[start:])
            assert b'PM: suspend exit' not in sleeping, 'Guest resumed before the wake stimulus'
            assert sleeping.index(b'LOCK_MAPPED') < sleeping.index(b'ZUNO_ALPHA_SLEEP_LOCK_CONFIRMED')
            assert sleeping.index(b'ZUNO_ALPHA_SLEEP_LOCK_CONFIRMED') < sleeping.index(b'PM: suspend entry')
            assert qmp.execute('query-status')['status'] == 'running', 'Expected s2idle guest execution'
            exits = log.count(b'PM: suspend exit')
            if wake_device == 'keyboard':
                qmp.key('shift')
            elif wake_device == 'gpio':
                qmp.execute('system_powerdown')
            wait('PM: suspend exit', exits + 1, timeout=25)
            probe('verify')
            type_text('wrong123')
            action('AUTH_DENIED', lambda: qmp.key('ret'))
            qmp.key('esc')
            login()
            cycles.append({'cycle': attempt, 'wake_source': wake_device,
                           'kernel_suspend_success': True, 'lock_before_suspend': True,
                           'boot_and_generation_preserved': True, 'pam_denied_and_unlocked': True})
        probe('finish')

    with tempfile.TemporaryDirectory(prefix='rc2-arm64-wake-', dir=private) as tmp:
        scratch = Path(tmp)
        image = SIGNED['seed_slots'](arch, scratch)
        image.chmod(0o600)
        VERSION['write_slot_a'](source, payload, image, scratch)
        share = scratch/'share'
        share.mkdir(mode=0o700)
        shutil.copyfile(ROOT/'tests/alpha-session/arm64-wake.sh', share/'arm64-wake.sh')
        dtb = None
        if wake_device in ('gpio', 'uefi-rtc'):
            dtb = scratch/'wake.dtb'
            if wake_device == 'uefi-rtc':
                prepare_dtb = runpy.run_path(str(ROOT/'scripts/prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb']
                prepare_dtb(dtb)
            else:
                gpio_device_tree(dtb)
        DESKTOP['run'](arch, image, scratch/'run.qcow2', output, authorization=authorization,
                       qa_share=share, image_format='qcow2', arm_wake_dtb=dtb, arm_direct_boot=boot_inputs)
    serial = output/'desktop.serial.log'
    assert b'ZUNO_M9 HEALTHY slot=A version=1.3.1 ' in serial.read_bytes()
    assert len(cycles) == 2
    result = {'candidate_id': 'managed-alpha-1-3-1-qemu-rc2-r2', 'architecture': arch,
              'signed_index_sha256': AUTH['R2_INDEX_SHA'], 'root_sha256': root_sha,
              'serial_sha256': sha(serial), 'machine': machine, 'cycles': cycles, 'physical_arm64': 'pending',
              'direct_kernel_boot': boot_inputs is not None}
    if boot_inputs:
        result['boot_sha256'] = {path.name: sha(path) for path in boot_inputs}
    (output/'arm64-wake.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--wake-device', choices=('uefi-rtc', 'keyboard', 'gpio', 'rtc'), default='uefi-rtc')
    parser.add_argument('--rtc-boot-inputs', type=Path)
    args = parser.parse_args()
    if not args.private.resolve().is_relative_to(AUTH['RC1'].parent) or args.private.stat().st_mode & 0o077:
        parser.error('Use a private test directory on Macintosh HD2 under ZunoOS/releases')
    if (args.wake_device == 'rtc') != (args.rtc_boot_inputs is not None):
        parser.error('RTC testing requires the kernel and initrd extracted from the RC2 root')
    boot_inputs = None
    if args.rtc_boot_inputs:
        boot_inputs = tuple(args.rtc_boot_inputs/name for name in ('zuno-vmlinuz', 'zuno-initrd'))
        if not all(path.is_file() for path in boot_inputs):
            parser.error('Missing extracted RC2 kernel or initrd')
        subprocess.run(['/usr/bin/shasum', '-a', '256', '-c', 'SHA256SUMS'],
                       cwd=args.rtc_boot_inputs, check=True)
    run(args.private, args.evidence, args.wake_device, boot_inputs)
