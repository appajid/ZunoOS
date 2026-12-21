"""Retry the signed Files update from the actual disks recovered by automatic rollback."""
import argparse
import configparser
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

rollback = runpy.run_path(str(Path(__file__).with_name('check-1314-automatic-rollback.py')))
signed, gate, desktop, files = (rollback[k] for k in ('signed', 'gate', 'desktop', 'files'))
read, require, sha = (signed[k] for k in ('read', 'require', 'sha'))
source = signed['evidence']
logs = source / 'recovered-picker-retry'
disks = signed['bulk'] / 'recovered-picker-retry'


def test(arch):
    recovered = read(rollback['evidence'] / arch / 'result.json')
    parent = rollback['disks'] / arch / 'ordinary.qcow2'
    chain = json.loads(subprocess.check_output(['qemu-img', 'info', '--backing-chain', '--output=json', parent]))
    expected = [parent.with_name(name + '.qcow2') for name in ('ordinary', 'fallback', 'trial', 'stage')]
    require([Path(part['filename']).resolve() for part in chain[:4]] == expected and
            all(not p.stat().st_mode & 0o222 for p in expected), 'Frozen recovery lineage')
    require(recovered['architecture'] == arch and recovered['next_cold_boot'] == 'B' and
            recovered['selection'] == ['A', 'B'] and recovered['notes'] == files['notes'], 'Recovery baseline')

    record = read(source / 'signed-bundle-verification.json')
    proof = record['architectures'][arch]
    request = source / 'Offline-Signing/signing-request.json'
    manifest = source / arch / 'update-manifest.raucm'
    media = (source / arch / 'media').resolve(strict=True)
    rescue = signed['boots']['package'] / 'media' / arch / 'managed-alpha-rescue.img'
    require(sha(request) == record['request_sha256'] == signed['pin'] and
            sha(manifest) == proof['manifest_sha256'] == read(request)['inputs'][arch + '-update-manifest.raucm'] and
            sha(source / 'public-signatures' / (arch + '-update.cms')) == proof['cms_sha256'] and
            sha(media / 'managed-alpha.raucb') == proof['bundle_sha256'] and
            sha(rescue) == read(source / arch / 'bundle-audit/verified.json')['rescue_sha256'], 'Signed inputs')
    cfg = configparser.ConfigParser()
    cfg.read(manifest)
    require(cfg['update']['version'] == '1.3.14' and
            cfg['update']['compatible'] == f'zunoos-managed-alpha-{arch}-update', 'Manifest identity')

    folder, out = disks / arch, logs / arch
    folder.mkdir(parents=True)
    out.mkdir(parents=True)
    fixture = folder / 'recovered.qcow2'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,fixture], check=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        gate['pressure']['control']['prepare_serial_fixture'](arch, fixture, out, rescue, arch, 'raw', Path(tmp))
    fixture.chmod(0o400)

    def picker(ui):
        rollback['check_notes'](ui)
        desktop['identity'](ui, '1.3.13', 'B')
        desktop['install_from_picker'](ui, proof)

    def check_updated(ui):
        desktop['identity'](ui, '1.3.14', 'A')
        ui.q.key('esc')
        if ui.out.name == 'updated':
            rollback['check_notes'](ui)
        else:
            files['reopen'](ui)

    for phase, ancestor, version, slot, setup, workflow in (
        ('picker','recovered','1.3.13','B',gate['console'],picker),
        ('updated','picker','1.3.14','A',gate['pressure']['restore_boot'],check_updated),
        ('ordinary','updated','1.3.14','A',None,check_updated)):
        gate['session']['desktop']['exercise'](
            arch, 'desktop', phase, ancestor, 'reboot', location=(disks, logs), expected_slot=slot,
            expected_version=version, memory_mib=1024, qa_serial_setup=setup, workflow=workflow,
            update_folder=media if phase == 'picker' else None)
        trace = (out / phase / 'boot.log').read_text()
        require(re.findall(r'GRUB_SELECT slot=([AB])', trace) == [slot] and 'HEALTH_FAILED' not in trace and
                all(t in trace for t in ('CONFIRM_MARKED slot=' + slot, f'HEALTHY slot={slot} version={version}',
                                         'LOGIN_ACTIVE', 'reboot: Power down')), phase + ' boot health')
        if phase == 'picker':
            require(trace.count('INSTALL_WORKER_BEGIN') == 1 and
                    'INSTALL_WORKER_BEGIN active=B bundle=managed-alpha.raucb' in trace, 'Single picker retry from B')
        if phase == 'ordinary':
            require('systemd.debug_shell=' not in trace and 'systemd.mask=zuno-session.service' not in trace,
                    'Ordinary boot configuration')
        else:
            for name, digest in files['notes'].items():
                require(f'{digest}  {name}' in trace and name + ': OK' in trace, 'Guest checksum for ' + name)
        print(arch, phase, 'passed', flush=True)

    final = folder / 'ordinary.qcow2'
    reference, size = signed['boots']['verified_source'](arch)
    a = signed['hash_root'](final, folder, cfg.getint('image.rootfs','size'), 'A')
    b = signed['hash_root'](final, folder, size, 'B')
    require(a['prefix_sha256'] == cfg['image.rootfs']['sha256'] and b == reference == recovered['slots']['B'],
            'Signed A and preserved B readbacks')
    signed['release']['write'](out / 'result.json', dict(architecture=arch, recovered_source=str(parent),
        boot_sequence=['1.3.13 B','1.3.14 A','1.3.14 A'], request_sha256=signed['pin'], signature=proof,
        slots={'A':a, 'B':b}, notes=files['notes']))
    print(arch, 'root readbacks passed', flush=True)


def report():
    lines = ['ZunoOS 1.3.14 desktop picker retry after automatic rollback', '11 December 2026', '']
    for arch in ('amd64', 'arm64'):
        r = read(logs / arch / 'result.json')
        require(r['architecture'] == arch and r['notes'] == files['notes'], 'Architecture result')
        lines += [arch + ' QEMU passed', '  ' + ' → '.join(r['boot_sequence']),
                  '  Installed slot A payload SHA-256  ' + r['slots']['A']['prefix_sha256'], '']
    lines += ['On each guest, the picker on recovered 1.3.13 B submitted the signed bundle once.',
              'The guest verified the manifest and payload, booted 1.3.14 A and confirmed it healthy.',
              'Files displayed both original notes on B, on the first A boot and on a further ordinary cold boot on A.',
              'Guest SHA-256 on B and on the first A boot matched the original saved files. A payload readback',
              'matched the signed manifest. The entire B root partition matched the verified predecessor.', '']
    lines += [digest + '  ' + name for name, digest in files['notes'].items()]
    lines += ['', 'Guest RAM was 1 GiB. Disposable QEMU disk overlays were stored on Seagate.',
              'The temporary serial console was removed before the final cold boot. Physical ARM64 testing remains pending.']
    (logs / 'Verified-results.txt').write_text('\n'.join(lines) + '\n')
    manifest = logs / 'Evidence-SHA256SUMS'
    evidence = sorted(p for p in logs.rglob('*') if p.is_file() and p != manifest)
    manifest.write_text(''.join(f'{sha(p)}  {p.relative_to(logs)}\n' for p in evidence))
    subprocess.run(['shasum','-a','256','--quiet','-c',manifest.name], cwd=logs, check=True)
    print(len(evidence), 'evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=('amd64', 'arm64', 'report'))
    target = parser.parse_args().target
    if target == 'report':
        report()
    else:
        test(target)
