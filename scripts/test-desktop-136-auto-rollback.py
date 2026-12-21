"""Exercise desktop-only automatic fallback from the staged, signed 1.3.6 update."""
import argparse
import configparser
import json
from pathlib import Path
import runpy

scripts = Path(__file__).resolve().parent
build = (scripts.parent / 'build').resolve()
candidate = build / 'abiword-ab-r1'
output = build / 'desktop-auto-rollback-1.3.6-r1'
desktop = runpy.run_path(str(scripts / 'run-alpha-session-desktop.py'))
serial_command = runpy.run_path(str(scripts / 'test-third-party-apk.py'))['serial_command']
sha = desktop['sha']


def read(path):
    return json.loads(path.read_bytes())


def run(arch, attempt):
    source = candidate / arch
    work = output / arch
    fixture = read(work / 'prepared.json')
    staged = read(source / 'stage-update-accepted.json')
    proof = read(candidate / 'signed-bundle-verification.json')['architectures'][arch]
    assert fixture['parent'] == str((source / staged['disk']).resolve())
    assert all(staged[key] == value for key, value in proof.items())
    assert sha(candidate / 'public-signatures' / f'{arch}-update.cms') == proof['cms_sha256']
    manifest = source / 'update-manifest.raucm'
    assert sha(manifest) == proof['manifest_sha256']
    spec = configparser.ConfigParser()
    spec.read(manifest)
    assert spec['update']['version'] == '1.3.6'
    assert spec['update']['compatible'] == f'zunoos-managed-alpha-{arch}-update'
    expected_b = spec['image.rootfs']['sha256']
    assert expected_b == staged['installed_root_sha256'] == fixture['signed_b_sha256']
    assert sha(source / 'media/managed-alpha.raucb') == proof['bundle_sha256']
    root_a = build / 'native-abiword-r1' / arch / 'root.squashfs'
    assert sha(root_a) == staged['root_sha256']
    evidence = work / f'automatic-{attempt}'
    record = {}
    def check(stage, q, log, action, wait, login, capture, send, type_text):
        if stage == 'desktop':
            return
        wait('root@zunoos:/#')
        action('ROLLBACK_QA_READY', lambda: send("stty -echo; echo ROLLBACK_QA_''READY"))
        cmd = serial_command(log, send, q.process)
        assert cmd('cat /usr/lib/zunoos/system-version') == '1.3.5'
        args = cmd('cat /proc/cmdline').split()
        assert 'rauc.slot=A' in args and 'systemd.mask=zuno-session.service' not in args
        assert cmd('systemctl is-active zuno-session.service') == 'active'
        assert cmd('findmnt -nro SOURCE -T /state/zuno-user') == '/dev/mapper/zuno-state'
        record['state_uuid'] = cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
        assert record['state_uuid'] == staged['state_uuid']
        record['boot_id'] = cmd('cat /proc/sys/kernel/random/boot_id')
        assert record['boot_id'] != staged['boot_id']
        record['boot_flags'] = cmd('grub-editenv /boot-state/grub/grubenv list').splitlines()
        assert {'B_TRY=1', 'A_OK=1', 'A_TRY=0'} <= set(record['boot_flags'])
        for slot, part, size, digest in [('A', 4, root_a.stat().st_size, staged['root_sha256']),
                                         ('B', 5, spec.getint('image.rootfs','size'), expected_b)]:
            actual = cmd(f'head -c {size} /dev/vda{part} | sha256sum', timeout=450).split()[0]
            assert actual == digest
            record[f'slot_{slot}_sha256'] = actual

    desktop['run'](arch, work / 'prepared.qcow2', evidence.with_suffix('.qcow2'), evidence,
                   image_format='qcow2', authorization=check, failed_trial_version='1.3.6',
                   shutdown_via_console=True, memory_mib=1536, vcpus=2)
    runtime = read(evidence / 'runtime.json')
    assert runtime['boot_sequence'] == ['B','A'] and runtime['guest_restarts'] == 1
    serial = (evidence / 'desktop.serial.log').read_bytes()
    pos = 0
    for marker in ('HEALTH_FAILED slot=B version=1.3.6', 'reboot: Restarting system', 'GRUB_SELECT slot=A',
                   'HEALTHY slot=A version=1.3.5', 'AUTH_DENIED', 'LOGIN_ACTIVE', 'DOCUMENT_OPEN bytes=16',
                   'LOCK_MAPPED', 'LOGIN_ACTIVE', 'SESSION_LOGOUT', 'CLEANUP_COMPLETE', 'GREETER_FRAME',
                   'LOGIN_ACTIVE', 'reboot: Power down'):
        pos = serial.index(marker.encode(), pos) + len(marker)
    for label in ('greeter', 'desktop', 'recovered-note'):
        assert sha(evidence / f'{label}.png') == runtime['screenshots'][label]['png_sha256']
    assert sha(evidence / 'desktop.serial.log') == runtime['serial_sha256']
    record.update(architecture=arch, boot_sequence=runtime['boot_sequence'], guest_restarts=1,
                  recovered_version='1.3.5', failed_version='1.3.6', manifest_sha256=proof['manifest_sha256'],
                  serial_sha256=runtime['serial_sha256'], evidence=str(evidence.relative_to(output)))
    (evidence / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=('amd64','arm64'))
    parser.add_argument('attempt', type=int)
    run(**vars(parser.parse_args()))
