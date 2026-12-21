#!/usr/bin/env python3
"""Run RC1-to-RC2 A/B updates and independent signed RC2 rescue."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import runpy
import secrets
import struct
import subprocess
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build/managed-alpha-rc2-r1'
TRUST = ROOT / 'build/a33-managed-alpha-r1'
BASES = ROOT / 'build/managed-alpha-1.3.0-qemu-rc1-tests'
HELPERS = runpy.run_path(str(ROOT / 'scripts/run-managed-alpha-qemu.py'))
Guest = HELPERS['Guest']
sha = HELPERS['digest']
ARCHES = ('amd64', 'arm64')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def overlay(backing, target):
    subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '-F', 'raw',
                    '-b', str(backing.resolve()), str(target)], check=True)


def seed_slots(arch, scratch):
    source = BASES / arch / 'fresh-installed.img'
    qa = BUILD / arch / 'qa-boot.ext2'
    test_image = scratch / 'slots.qcow2'
    with source.open('rb') as disk:
        disk.seek(512)
        header = disk.read(512)
        table_lba, count, width, crc = struct.unpack_from('<QIII', header, 72)
        require(header[:8] == b'EFI PART' and (count, width) == (128, 128), 'Invalid RC1 EFI table')
        disk.seek(table_lba * 512)
        table = disk.read(count * width)
        row = table[2*width:3*width]
        require(zlib.crc32(table) == crc and row[56:].decode('utf-16le').rstrip('\0') == 'ZUNOBOOT',
                'Invalid RC1 boot partition')
        first, last = struct.unpack_from('<QQ', row, 32)
        size = (last - first + 1) * 512
        require(size == qa.stat().st_size == 64 * 1024**2, 'Unexpected RC1 boot partition size')
        disk.seek(first * 512)
        require(disk.read(size) == (BUILD/arch/'qa-boot.original.ext2').read_bytes(),
                'RC1 boot partition differs from verified source')
    overlay(source, test_image)
    qa_link = scratch / 'boot.ext2'
    qa_link.symlink_to(qa.resolve())
    subprocess.run(['qemu-io', '-f', 'qcow2', '-c', f'write -q -s {qa_link.name} {first*512} {size}',
                    str(test_image.resolve())], cwd=scratch, check=True)
    return test_image


def slot_check(device, size, expected):
    require(re.fullmatch(r'[0-9a-f]{64}', expected) and size > 0, 'Invalid slot fingerprint')
    return (f"test \"$(head -c {size} /dev/vda{device} | sha256sum | cut -d' ' -f1)\" = {expected}")


def credentials_absent(log, keys):
    require(not any(value.encode() in log.read_bytes() for value in keys.values()),
            f'A test credential appeared in {log.name}')


def run_updates(arch, evidence, revision):
    work = BUILD.with_name(f'managed-alpha-rc2-{revision}') / arch
    out = evidence / arch / 'updates'
    out.mkdir(parents=True)
    keys = json.loads((ROOT/'config/c2-credentials.local.json').read_bytes())[arch]
    (expected,) = (work/'expected-root.txt').read_text().split()[:1]
    manifest = sha(work/'update-manifest.raucm')
    size = (work/'managed-alpha.squashfs').stat().st_size
    old_root = TRUST/arch/'managed-alpha.squashfs'
    old_size = old_root.stat().st_size
    old_snapshot = ROOT/'build/alpha-session-gate-r1'/arch/'roots.sha256'
    old_expected = old_snapshot.read_text().splitlines()[0].split()[0]
    bundle = work/'fixtures/managed-alpha.raucb'
    results = []

    scratch_root = work if revision == 'r3' else Path('/private/tmp')
    with tempfile.TemporaryDirectory(prefix=f'rc2-{arch}-slots-', dir=scratch_root) as directory:
        scratch = Path(directory)
        image = seed_slots(arch, scratch)
        if revision == 'r3':
            auth = runpy.run_path(str(ROOT/'scripts/run-rc2-authorization.py'))
            previous = auth['signed_r2_evidence']()['architectures'][arch]['updates']
            prior = BUILD.with_name('managed-alpha-rc2-r2')/arch/'managed-alpha.squashfs'
            old_expected, old_size = previous['root_sha256'], prior.stat().st_size
            require(sha(prior) == old_expected, 'R2 upgrade source differs from its authenticated root')
            for slot in ('A','B'):
                auth['VERSION']['write_root_slot'](BASES/arch/'fresh-installed.img', prior, image, scratch, slot)
        steps = (
            ('A', 'B', (4, old_size, old_expected)),
            ('B', 'A', (5, size, expected)),
            ('A', None, (4, size, expected)),
        )
        for sequence, (slot, target, active) in enumerate(steps, 1):
            label = f'{sequence}-{slot}-to-{target}' if target else f'{sequence}-cold-{slot}'
            log = out/f'{label}.serial.log'
            guest_tmp = scratch/label
            guest_tmp.mkdir()
            extras = (
                '-device', 'virtio-gpu-pci,xres=1024,yres=768',
                '-fsdev', f'local,id=bundle,path={bundle.parent.resolve()},security_model=none,readonly=on',
                '-device', 'virtio-9p-pci,fsdev=bundle,mount_tag=alpha-fixtures',
            )
            guest = Guest(arch, image, log, guest_tmp, extras, image_format='qcow2')
            try:
                guest.wait(f'ZUNO_M9 GRUB_SELECT slot={slot}', keys['disk'])
                guest.wait(f'ZUNO_M9 HEALTHY slot={slot}', keys['disk'])
                guest.send("stty -echo; printf '\nRC2_DEBUG_SHELL_READY\n'")
                guest.wait('\nRC2_DEBUG_SHELL_READY')
                HELPERS['check_policies'](guest, TRUST, ('update', 'bootstrap'))
                checks = [
                    slot_check(*active),
                    "test \"$(cat /var/lib/zuno-user/c2-persistence.txt)\" = 'A3.2 saved note!'",
                    f"grep -Fxq 'compatible=zunoos-managed-alpha-{arch}-update' /etc/rauc/system.conf",
                ]
                if sequence > 1:
                    checks.extend((
                        "test -x /usr/lib/zunoos/zuno-sleep-guard",
                        "test \"$(readlink /etc/systemd/system/sleep.target.requires/zuno-sleep-guard.service)\" = ../zuno-sleep-guard.service",
                    ))
                    if revision in ('r2','r3'):
                        checks.append("test \"$(cat /usr/lib/zunoos/system-version)\" = 1.3.1")
                guest.send(' && '.join(checks + ["printf 'RC2_ACTIVE_SLOT_AND_SAVED_NOTE_OK\n'"]))
                guest.wait('RC2_ACTIVE_SLOT_AND_SAVED_NOTE_OK')
                if target:
                    guest.send("mount -t 9p -o trans=virtio,version=9p2000.L,ro alpha-fixtures /state/inbox && "
                               "/usr/lib/zunoos/zuno-update stage managed-alpha.raucb; result=$?; "
                               'while [ "$result" = 75 ]; do sleep 1; /usr/lib/zunoos/zuno-update stage-status; result=$?; done; '
                               "printf 'RC2_STAGE_EXIT=%s\n' \"$result\"")
                    trace = guest.wait('RC2_STAGE_EXIT=0', timeout=1200)
                    require(f'ZUNO_TRUST VERIFIED manifest_sha256={manifest} payload_verity=1'.encode() in trace
                            and b'INSTALL_WORKER_COMPLETE verified_exit=0' in trace,
                            f'{arch} {slot}→{target} did not authenticate and install the RC2 bundle')
                    guest.send(slot_check(4 if target == 'A' else 5, size, expected)
                               + " && printf 'RC2_INSTALLED_SLOT_READBACK_OK\n'")
                    guest.wait('RC2_INSTALLED_SLOT_READBACK_OK', timeout=420)
                else:
                    guest.send(' && '.join([
                        slot_check(5, size, expected),
                        "grub-editenv /boot-state/grub/grubenv list | grep -Fx 'ORDER=A B'",
                        *[f"grub-editenv /boot-state/grub/grubenv list | grep -Fx '{item}'"
                          for item in ('STATE_SCHEMA=1', 'A_OK=1', 'A_TRY=0', 'B_OK=1', 'B_TRY=0')],
                        "printf 'RC2_BOTH_SLOTS_HEALTHY_READBACK_OK\n'",
                    ]))
                    guest.wait('RC2_BOTH_SLOTS_HEALTHY_READBACK_OK', timeout=420)
                guest.shutdown('sync; systemctl poweroff')
            finally:
                guest.close()
            credentials_absent(log, keys)
            results.append({'booted_slot': slot, 'updated_slot': target, 'log': log.name,
                            'serial_sha256': sha(log)})
        if revision == 'r3':
            # Boot the disk that RAUC just installed into A and B. The same
            # diagnostic boot partition used for slot inspection is present.
            display = runpy.run_path(str(ROOT/'scripts/run-rc2-display-preflight.py'))
            dtb = None
            if arch == 'arm64':
                dtb = scratch/'profile.dtb'
                runpy.run_path(str(ROOT/'scripts/prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
            image.chmod(0o400)
            display['desktop']['run'](arch, image, scratch/'updated-desktop.qcow2',
                                     out/'installed-desktop', exercise=display['check_scaled_settings'],
                                     image_format='qcow2', arm_wake_dtb=dtb, gpu_size=(2048,1536))
    (out/'verified.json').write_text(json.dumps({
        'architecture': arch, 'root_sha256': expected, 'manifest_sha256': manifest,
        'signed_bundle_sha256': sha(bundle), 'steps': results, 'physical_arm64': 'pending',
        'revision': revision,
    }, indent=2) + '\n')
    print(arch, 'RC2_SIGNED_AB_PASS', flush=True)


def run_rescue(arch, evidence, revision):
    work = BUILD.with_name(f'managed-alpha-rc2-{revision}') / arch
    out = evidence / arch / 'rescue'
    out.mkdir(parents=True)
    keys = {role: secrets.token_hex(16) for role in ('disk', 'recovery', 'login')}
    image = work/'managed-rescue.img'
    log = out/'signed-rescue.serial.log'
    scratch_root = work if revision == 'r3' else Path('/private/tmp')
    with tempfile.TemporaryDirectory(prefix=f'rc2-{arch}-rescue-', dir=scratch_root) as directory:
        scratch = Path(directory)
        workspace = scratch/'work.qcow2'
        overlay(BUILD/arch/'signed-rescue-work.img', workspace)
        extras = ('-drive', f'file={workspace},format=qcow2,if=virtio,discard=unmap')
        if revision == 'r3':
            size = (BASES/arch/'fresh-installed.img').stat().st_size
            fresh = scratch/'fresh.qcow2'
            subprocess.run(['qemu-img','create','-q','-f','qcow2',str(fresh),str(size)],check=True)
            extras += ('-drive', f'file={fresh},format=qcow2,if=virtio,detect-zeroes=unmap,discard=unmap')
        guest = Guest(arch, image.resolve(), log, scratch, extras, readonly=True)
        try:
            guest.wait('ZUNO_RESCUE# ', timeout=420)
            guest.send("stty -echo; printf '\nRC2_SIGNED_RESCUE_READY\n'")
            guest.wait('\nRC2_SIGNED_RESCUE_READY')
            HELPERS['check_policies'](guest, TRUST, ('rescue', 'bootstrap'))
            HELPERS['provision_from_signed_rescue'](
                guest, arch, work, keys, expected_version='1.3.1' if revision in ('r2','r3') else None)
            guest.send(
                'disk=$(losetup --read-only --find --show --partscan /work/managed-alpha.img) && '
                "printf 'RC2_RECOVERY_KEY_CHECK\n' && IFS= read -r credential && "
                'printf "%s" "$credential" | cryptsetup open --test-passphrase --key-file - "${disk}p6" && '
                "unset credential && losetup -d \"$disk\" && printf 'RC2_RECOVERY_KEY_ACCEPTED\n'"
            )
            guest.wait('RC2_RECOVERY_KEY_CHECK')
            guest.send(keys['recovery'])
            guest.wait('RC2_RECOVERY_KEY_ACCEPTED', timeout=180)
            if revision == 'r3':
                guest.send(f'test "$(stat -c %s /work/managed-alpha.img)" = {size} && '
                           f'test "$(blockdev --getsize64 /dev/vdc)" = {size} && '
                           'cat /work/managed-alpha.img > /dev/vdc && sync && '
                           'test "$(sha256sum /work/managed-alpha.img | cut -c1-64)" = '
                           '"$(sha256sum /dev/vdc | cut -c1-64)" && echo R3_FRESH_EXPORT_VERIFIED')
                guest.wait('R3_FRESH_EXPORT_VERIFIED',timeout=1500)
            guest.shutdown('sync; umount /work && poweroff -f')
        finally:
            guest.close()
        credentials_absent(log, keys)
        if revision == 'r3':
            bootlog = out/'ordinary-2x.serial.log'
            devices = ('-device','virtio-gpu-pci,xres=2048,yres=1536','-device','qemu-xhci',
                       '-device','usb-kbd','-device','usb-tablet')
            if arch == 'arm64':
                dtb = scratch/'wake.dtb'
                runpy.run_path(str(ROOT/'scripts/prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
                devices += ('-dtb',str(dtb))
            boot = Guest(arch,fresh,bootlog,scratch,devices,image_format='qcow2',arm_device_tree=arch=='arm64')
            try:
                boot.wait('ZUNO_M9 GRUB_SELECT slot=A')
                boot.wait('ZUNO_M9 HEALTHY slot=A version=1.3.1',keys['recovery'])
                trace = bootlog.read_bytes()
                require(boot.unlock_count == 1 and b'logical=1024x768 scale=2' in trace
                        and b'GREETER_FRAME' in trace and b'debug-shell.service' not in trace,
                        'Ordinary high-density rescue installation did not reach the graphical greeter')
            finally:
                boot.close()
                credentials_absent(bootlog,keys)
    (out/'verified.json').write_text(json.dumps({
        'architecture': arch, 'signed_rescue_sha256': sha(image), 'serial_sha256': sha(log),
        'signed_pin_sha256': sha(work/'rescue-template-pin.txt'),
        'read_only_rescue': True, 'recovery_key_accepted': True, 'physical_arm64': 'pending',
        'revision': revision, 'installed_slot_version': '1.3.1' if revision in ('r2','r3') else None,
    }, indent=2) + '\n')
    print(arch, 'RC2_SIGNED_RESCUE_PASS', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--target', choices=('updates', 'rescue'), required=True)
    parser.add_argument('--arch', choices=ARCHES, action='append')
    parser.add_argument('--revision', choices=('r1', 'r2', 'r3'), default='r1')
    args = parser.parse_args()
    test = {'updates': run_updates, 'rescue': run_rescue}[args.target]
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda arch: test(arch, args.evidence, args.revision), args.arch or ARCHES))


if __name__ == '__main__':
    main()
