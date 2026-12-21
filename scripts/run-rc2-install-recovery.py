#!/usr/bin/env python3
"""Exercise interrupted installation, firmware fallback and operator rollback on RC2 R2."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import struct
import subprocess
import zlib

ROOT = Path(__file__).resolve().parents[1]
TRUST = runpy.run_path(str(ROOT/'scripts/run-rc2-trust-gate.py'))
AUTH, SIGNED, VERSION = (TRUST[key] for key in ('AUTH', 'SIGNED', 'VERSION'))
sha, require = TRUST['sha'], TRUST['require']
MIB = 1024 * 1024
UPDATE = '/usr/lib/zunoos/zuno-update'
RECEIPT = '/state/rauc/update-receipt'
NOTE = '/var/lib/zuno-user/c2-persistence.txt'
MOUNT = 'mount -t 9p -o ro,trans=virtio,version=9p2000.L,msize=1048576 rc2-media /state/inbox'


def block_offset(source, slot):
    with source.open('rb') as disk:
        disk.seek(512)
        header = disk.read(512)
        table_lba, count, width, crc = struct.unpack_from('<QIII', header, 72)
        require(header[:8] == b'EFI PART' and (count, width) == (128, 128), 'Unexpected GPT')
        disk.seek(table_lba * 512)
        table = disk.read(count * width)
        row = table[width * (3 if slot == 'A' else 4):][:width]
        require(zlib.crc32(table) == crc and row[56:].decode('utf-16le').rstrip('\0') == f'ZUNO_ROOT_{slot}',
                'Unexpected slot geometry')
        return struct.unpack_from('<Q', row, 32)[0] * 512


def sample(path, offset):
    with path.open('rb') as stream:
        stream.seek(offset)
        data = stream.read(MIB)
        require(len(data) == MIB, 'Short sample')
        return hashlib.sha256(data).hexdigest()


def child(parent, target):
    require(not target.exists(), 'Refusing to reuse a case disk')
    subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '-F', 'qcow2',
                    '-b', str(parent.resolve()), str(target)], check=True)
    return target


def check(guest, name, command, timeout=300):
    marker = f'RC2_RECOVERY_{name}'
    guest.send(f'( {command} ); rc=$?; printf "\\n{marker}_%s_END\\n" "$rc"')
    output = guest.wait('_END\r\n', timeout=timeout)
    require(f'{marker}_0_END'.encode() in output, f'{name} failed in {guest.log}')
    return output


def run(arch, work, evidence):
    media = AUTH['signed_r2_evidence']()['architectures'][arch]
    source = VERSION['RC1']/arch/'fresh-installed.img'
    root = VERSION['R2']/arch/'managed-alpha.squashfs'
    package = TRUST['PACKAGE']
    bundle = package/'media'/arch/'managed-alpha-update.raucb'
    require(sha(bundle) == media['updates']['signed_bundle_sha256'] and
            sha(root) == media['updates']['root_sha256'], 'Release media mismatch')
    require(work.resolve().is_relative_to(TRUST['RELEASES']) and work.stat().st_mode & 0o077 == 0,
            'Use private HD2 scratch')
    scratch = work/arch
    scratch.mkdir(mode=0o700)
    evidence.mkdir(mode=0o700, parents=True)
    keys = json.loads((ROOT/'config/c2-credentials.local.json').read_bytes())[arch]
    extras = ('-device', 'virtio-gpu-pci,xres=1024,yres=768', '-device', 'qemu-xhci',
              '-device', 'usb-kbd', '-device', 'usb-tablet', '-virtfs',
              f'local,path={bundle.parent},mount_tag=rc2-media,security_model=none,readonly=on')
    if arch == 'arm64':
        dtb = scratch/'arm64.dtb'
        runpy.run_path(str(ROOT/'scripts/prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
        extras += ('-dtb', str(dtb))
    size, expected = root.stat().st_size, media['updates']['root_sha256']
    b_offset = block_offset(source, 'B')
    early, late = 4, size//MIB - 2
    early_new = sample(root, early*MIB)
    canary = hashlib.sha256(bytes([0xa5])*MIB).hexdigest()
    require(early_new != canary and sample(root, late*MIB) != canary, 'Indistinguishable sample')
    def sample_check(mib, digest):
        return f'test "$(dd if=/dev/vda5 bs=1M count=1 skip={mib} status=none | sha256sum | cut -d\' \' -f1)" = {digest}'
    slots = {s: SIGNED['slot_check'](n, size, expected) for s, n in [('A',4), ('B',5)]}
    result = {'architecture': arch, 'index_sha256': AUTH['R2_INDEX_SHA'], 'root_sha256': expected,
              'signed_bundle_sha256': sha(bundle), 'logs': {}}
    @contextmanager
    def boot(disk, label):
        folder = scratch/label
        folder.mkdir()
        log = evidence/(label+'.serial.log')
        guest = TRUST['Guest'](arch, disk, log, folder, extras, image_format='qcow2', arm_device_tree=arch=='arm64')
        print(arch, label, flush=True)
        try:
            yield guest
        finally:
            guest.close()
            SIGNED['credentials_absent'](log, keys)
        result['logs'][log.name] = sha(log)

    def ready(guest, slot, unlock='disk'):
        guest.wait(f'ZUNO_M9 GRUB_SELECT slot={slot}', keys[unlock])
        guest.wait(f'ZUNO_M9 HEALTHY slot={slot} version=1.3.1', keys[unlock])
        guest.send("stty -echo; printf '\\nRC2_CASE_READY\\n'")
        guest.wait('\nRC2_CASE_READY')
        check(guest, 'STATE', f'test "$(cat {NOTE})" = "A3.2 saved note!" && '
              'grub-editenv /boot-state/grub/grubenv list | grep -Fx STATE_SCHEMA=1 && '
              'findmnt -n -o OPTIONS /state | grep -Eq "(^|,)rw(,|$)" && '+slots[slot])

    def invariant(guest):
        check(guest, 'PRESERVED', f'sha256sum -c /state/rc2-recovery-invariants && '
              f'test "$(stat -c %u:%g:%a {NOTE})" = "$(cat /state/rc2-note-mode)"')

    cut = SIGNED['seed_slots'](arch, scratch)
    VERSION['write_root_slot'](source, root, cut, scratch, 'A')
    # Tag only the disposable inactive B. Two known blocks distinguish a partial
    # copy even when the old and new compressed payloads share most data.
    for index in (early, late):
        subprocess.run(['qemu-io','-f','qcow2','-c',f'write -q -P 165 {b_offset+index*MIB} {MIB}',
                        str(cut)],check=True)
    with boot(cut, '01-mid-write') as guest:
        ready(guest, 'A')
        check(guest, 'BASE', f'{MOUNT} && {sample_check(early, canary)} && {sample_check(late, canary)} && '
              f'sha256sum {NOTE} /etc/machine-id /etc/shadow > /state/rc2-recovery-invariants && '
              f'stat -c %u:%g:%a {NOTE} > /state/rc2-note-mode && sync')
        guest.send(f'{UPDATE} stage {bundle.name} &')
        trace = guest.wait('60% Copying image to rootfs.1', timeout=1200)
        require(f'VERIFIED manifest_sha256={media["updates"]["manifest_sha256"]}'.encode() in trace,
                'Updater did not verify the exact manifest')
        check(guest, 'FLUSH_PARTIAL', 'pid=$(systemctl show -p MainPID --value rauc.service) && '
              'test "$pid" -gt 1 && kill -STOP "$pid" && sync && '+
              sample_check(early, early_new)+' && '+sample_check(late, canary))
        guest.close()
        stopped = guest.log.read_bytes()
        require(b'Copying image to rootfs.1 done.' not in stopped and b'INSTALL_WORKER_COMPLETE' not in stopped,
                'Missed the mid-write window')
    recovered = child(cut, scratch/'retried.qcow2')
    with boot(recovered, '02-recovered-A-retry') as guest:
        ready(guest, 'A', 'recovery')
        invariant(guest)
        check(guest, 'PARTIAL_B', sample_check(early, early_new)+' && '+sample_check(late, canary))
        refusal = check(guest, 'PENDING', f'{UPDATE} stage-status; rc=$?; test "$rc" = 1 && '
                        f"grep -E '^[0-9a-f]{{32}} A pending$' {RECEIPT}")
        require(b'STAGE_INTERRUPTED reboot_allowed=0' in refusal, 'Interrupted request was not refused')
        old_id = re.search(rb'([a-f0-9]{32}) A pending', refusal).group(1).decode()
        check(guest, 'REMOUNT', MOUNT)
        retried = check(guest, 'SIGNED_RETRY', f'{UPDATE} stage {bundle.name}; rc=$?; '
                        f'while [ "$rc" = 75 ]; do sleep 1; {UPDATE} stage-status; rc=$?; done; test "$rc" = 0 && '
                        f"grep -E '^[0-9a-f]{{32}} A ready$' {RECEIPT}", timeout=1400)
        new_id = re.search(rb'([a-f0-9]{32}) A ready', retried).group(1).decode()
        require(old_id != new_id and b'INSTALL_WORKER_COMPLETE verified_exit=0' in retried and
                f'VERIFIED manifest_sha256={media["updates"]["manifest_sha256"]}'.encode() in retried,
                'Retry receipt or authenticated completion missing')
        check(guest, 'REPAIRED_B', slots['B']+" && grub-editenv /boot-state/grub/grubenv list | grep -Fx 'ORDER=B A'")
        guest.shutdown('sync; systemctl poweroff')

    broken = child(recovered, scratch/'broken-B.qcow2')
    subprocess.run(['qemu-io', '-f','qcow2','-c',f'write -q -P 0 {b_offset} 4096',str(broken)], check=True)
    with boot(broken, '03-unbootable-B-fallback') as guest:
        guest.wait('ZUNO_M9 GRUB_SELECT slot=B')
        ready(guest, 'A')
        require(b'HEALTHY slot=B' not in guest.log.read_bytes(), 'Damaged B confirmed healthy')
        invariant(guest)
        check(guest, 'FAILED_B', 'grub-editenv /boot-state/grub/grubenv list | grep -Fx B_TRY=1 && '
              'test "$(od -An -tu4 -N4 /dev/vda5 | tr -d " ")" = 0')
        guest.shutdown('sync; systemctl poweroff')

    healthy = child(recovered, scratch/'working-B.qcow2')
    with boot(healthy, '04-healthy-B-rollback') as guest:
        ready(guest, 'B')
        invariant(guest)
        check(guest, 'ROLLBACK', "rauc status mark-active other && grub-editenv /boot-state/grub/grubenv list | grep -Fx 'ORDER=A B'")
        guest.shutdown('sync; systemctl poweroff')
    with boot(healthy, '05-cold-rollback-A') as guest:
        ready(guest, 'A', 'recovery')
        invariant(guest)
        check(guest, 'BOTH_HEALTHY', slots['B']+' && '+
              ' && '.join(f"grub-editenv /boot-state/grub/grubenv list | grep -Fx '{v}'"
                          for v in ('ORDER=A B','A_OK=1','B_OK=1','A_TRY=0','B_TRY=0')))
        guest.shutdown('sync; systemctl poweroff')
    result.update({'result':'verified','old_request':old_id,'retry_request':new_id,
                   'partial_B_samples_MiB':[early,late], 'physical_arm64':'pending'})
    (evidence/'verified.json').write_text(json.dumps(result,indent=2)+'\n')
    print(arch, 'INSTALL_RECOVERY_PASS', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=('amd64','arm64'))
    parser.add_argument('work', type=Path)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    run(args.arch, args.work, args.evidence)
