"""Exercise a denied save and retry in native Files on full encrypted Personal storage."""
import argparse
import configparser
import hashlib
import os
from pathlib import Path
import re
import runpy

from test_desktop import chord

scripts = Path(__file__).resolve().parent
base = runpy.run_path(str(scripts / 'check-1313-dpkg-backup.py'))
gate, boots, release, require = (base[key] for key in ('gate', 'boots', 'release', 'require'))
files = base['previous']['cut']
bulk = boots['package'].parent / 'ZunoOS-1313-r1-full-personal'
reports = release['evidence'] / 'full-personal'
old_name, old_body = files['first']
new_name, new_body = 'cedar.txt', 'Cedar after space recovery'
personal = '/state/zuno-user'
filler = '/state/.zuno-capacity-test'
notes = {name: hashlib.sha256(body.encode()).hexdigest() for name, body in ((old_name, old_body), (new_name, new_body))}


def verify_note(g, name):
    gate['check'](g, f'cd {personal}; echo "{notes[name]}  {name}" | sha256sum -c -')


def storage(ui, check_guidance, shell_digest=None):
    g = ui.guest
    check = gate['check']
    if shell_digest:
        check(g, f'echo "{shell_digest}  /usr/lib/zunoos/zuno-shell" | sha256sum -c -; '
                 'test "$(findmnt -n -o FSTYPE -T /usr/lib/zunoos/zuno-shell)" = squashfs')
    verify_note(g, old_name)
    files['native']['show_files'](ui)
    files['preview'](ui, old_name, old_body)
    check(g, f'test "$(findmnt -no SOURCE /state)" = /dev/mapper/zuno-state; test ! -e {filler}; '
          f'test ! -e {personal}/{new_name}; sync; set -- $(stat -f -c "%a %S" {personal}); '
          'size=$(($1*$2)); test "$size" -gt 1048576; test "$size" -lt 17179869184; '
          f'echo SPACE_BEFORE=$size; touch {filler}; offset=0; block=$2; chunk=$size; '
          'for i in $(seq 1 128); do available=$(stat -f -c %a /state); test "$available" -ne 0 || break; '
          'left=$((available*block)); if test "$chunk" -gt "$left"; then chunk=$left; fi; '
          f'if fallocate -o "$offset" -l "$chunk" {filler} 2>/dev/null; then offset=$((offset+chunk)); '
          'else chunk=$((chunk/2/block*block)); test "$chunk" -ge "$block" || break; fi; done; sync; '
          f'echo SPACE_FULL=$(stat -f -c %a {personal}); test "$(stat -f -c %a {personal})" = 0')
    chord(ui.q, 'ctrl', 'n')
    ui.type_text(new_name)
    ui.q.key('tab')
    ui.type_text(new_body)
    ui.event('FILE_ACTION kind=5 ok=0', lambda: chord(ui.q, 'ctrl', 's'))
    visible = ' '.join(ui.snap('save-refused').lower().split())
    if check_guidance:
        require('storage is full' in visible and 'save again' in visible, 'Visible storage guidance')
    verify_note(g, old_name)
    check(g, f'test ! -e {personal}/{new_name}; unlink {filler}; sync; '
          f'set -- $(stat -f -c "%a %S" {personal}); echo SPACE_RELEASED=$(($1*$2)); test "$1" -gt 0')
    ui.event('FILE_ACTION kind=5 ok=1', lambda: chord(ui.q, 'ctrl', 's'))
    verify_note(g, new_name)
    ui.q.key('esc')
    ui.q.key('esc')

def reopen(ui):
    files['native']['show_files'](ui)
    for name, body in ((old_name, old_body), (new_name, new_body)):
        files['preview'](ui, name, body)
    ui.q.key('esc')


def test(arch, attempt, engineering, candidate_build=None):
    ref, length = boots['verified_source'](arch)
    version = '1.3.14' if candidate_build else '1.3.13'
    disks, logs = bulk, reports
    if candidate_build:
        disks = bulk.parent / 'ZunoOS-full-personal-1314-r1'
        logs = reports.parents[1] / 'full-personal-1314-r1'
    directory, out = disks / arch, logs / arch
    directory.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    if candidate_build:
        manifest = configparser.ConfigParser()
        manifest.read(out / 'update-manifest.raucm')
        image_hash = manifest['image.rootfs']['sha256']
        length = manifest.getint('image.rootfs', 'size')
        require(manifest['update']['version'] == version and
                manifest['update']['compatible'] == f'zunoos-managed-alpha-{arch}-update' and
                (out/'root.squashfs').stat().st_size == length and
                release['sha'](out/'root.squashfs') == image_hash, 'Candidate manifest')
    else:
        source = boots['package'].parent / 'ZunoOS-1313-r1-dpkg-restore' / arch / 'cold.qcow2'
        record = base['read'](release['evidence'] / 'dpkg-restore' / arch / 'result.json')
        require(record['root_readback'] == ref, 'Verified signed parent')
        fixture = out / 'fixture'
        if not fixture.exists():
            gate['pressure']['prepare'](arch, directory, fixture, source, release)
    share = directory / 'shell-fix/artifacts' if engineering else None
    def setup_storage(g):
        gate['pressure']['restore_boot'](g)
        if engineering:
            digest = release['sha'](share / 'zuno-shell')
            gate['check'](g, 'mkdir /run/test-shell; mount -t 9p -o ro,trans=virtio zuno-updates /run/test-shell; '
                          'cp /run/test-shell/zuno-shell /run/capacity-shell; chmod 755 /run/capacity-shell; '
                          f'echo "{digest}  /run/capacity-shell" | sha256sum -c -; '
                          'mount --bind /run/capacity-shell /usr/lib/zunoos/zuno-shell; '
                          'mount -o remount,bind,ro,exec /usr/lib/zunoos/zuno-shell; systemctl restart zuno-session.service')
            g.wait('GREETER_FRAME', timeout=120)

    def verify_storage(ui):
        digest = release['sha'](directory / candidate_build / 'inputs/zuno-shell') if candidate_build else None
        storage(ui, bool(engineering or candidate_build), digest)

    parent = (candidate_build + '/preview') if candidate_build else 'fixture'
    for label, setup, flow in [('storage', setup_storage, verify_storage), ('cold', None, reopen)]:
        phase = ('engineering-' if engineering else '') + f'{label}-{attempt}'
        gate['session']['desktop']['exercise'](arch, 'desktop', phase, parent, 'reboot', location=(disks, logs),
            expected_slot='B', expected_version=version, memory_mib=1024, qa_serial_setup=setup, workflow=flow,
            update_folder=share if setup else None)
        trace = (out / phase / 'boot.log').read_text()
        require(trace.count('GRUB_SELECT slot=') == 1 and 'HEALTH_FAILED' not in trace and 'reboot: Power down' in trace,
                'Single healthy boot and orderly shutdown')
        if setup is None:
            require('systemd.debug_shell=' not in trace, 'Ordinary boot')
        parent = phase
        print(arch, phase, 'passed', flush=True)
    root = boots['prior']['retry']['rollback']['trial']['hash_root'](directory / (parent + '.qcow2'), directory, length, 'B')
    if candidate_build:
        require(root['prefix_sha256'] == image_hash, 'Cold-booted payload matches signing manifest')
    else:
        require(root == ref, 'Signed slot B readback')
    prefix = 'engineering-' if engineering else ''
    log = (out / f'{prefix}storage-{attempt}/boot.log').read_text()
    space = {key: int(re.search(r'(?m)^SPACE_' + key + r'=(\d+)', log)[1]) for key in ('BEFORE', 'FULL', 'RELEASED')}
    release['write'](out / parent / 'result.json', dict(engineering_shell=engineering, architecture=arch, slot='B', version=version,
                    free_before_bytes=space['BEFORE'], full_available_blocks=space['FULL'], free_after_bytes=space['RELEASED'],
                    note_sha256=notes, root_readback=root))


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=release['arches'])
    parser.add_argument('attempt', type=int)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--candidate-build', choices=['build-1'])
    mode.add_argument('--engineering', action='store_true')
    args = parser.parse_args()
    test(args.arch, args.attempt, args.engineering, args.candidate_build)
