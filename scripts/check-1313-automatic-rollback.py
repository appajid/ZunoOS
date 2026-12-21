"""Boot a failed signed 1.3.13 trial on A and verify the retained backups on B."""
import configparser
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

scripts = Path(__file__).resolve().parent
signed = runpy.run_path(str(scripts / 'check-signed-1313-backups.py'))
trial = signed['session']['retry']['rollback']['trial']
release, require = signed['release'], signed['require']
read, sha = signed['read'], release['sha']
disks = signed['bulk'] / 'automatic-rollback'
logs = signed['evidence'] / 'automatic-rollback'


def qualify(arch):
    parent = signed['disks'] / arch / 'install.qcow2'
    prior = signed['logs'] / arch
    before = read(prior / 'install/before.json')
    require(set(before) == set(signed['files']) and before == read(prior / 'install/after-install.json'),
            'Five staged baseline backups required')
    source = signed['evidence']
    request = source / 'Offline-Signing/signing-request.json'
    manifest = source / arch / 'update-manifest.raucm'
    require(sha(request) == signed['pin'] and
            sha(manifest) == read(request)['inputs'][arch+'-update-manifest.raucm'], 'Reviewed manifest')
    cfg = configparser.ConfigParser()
    cfg.read(manifest)
    require(cfg['update']['version'] == '1.3.13', 'Candidate version')
    install = (prior / 'install/boot.log').read_text()
    require('ZUNO_TRUST VERIFIED manifest_sha256='+sha(manifest)+' payload_verity=1' in install and
            'INSTALL_WORKER_COMPLETE verified_exit=0' in install and 'GRUB_SELECT slot=A' not in install,
            'Unbooted signed A after a successful installation')
    rescue = release['package'] / 'media' / arch / 'managed-alpha-rescue.img'
    require(sha(rescue) == read(source / arch / 'bundle-audit/verified.json')['rescue_sha256'], 'Rescue identity')
    folder, evidence = disks / arch, logs / arch
    folder.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    candidate = cfg['image.rootfs']
    expected_b = signed['session']['authenticated_slot_b_digest'](arch)

    def read_slots(disk):
        a = trial['hash_root'](disk, folder, int(candidate['size']), 'A')
        b = trial['hash_root'](disk, folder, 0, 'B')
        require(a['prefix_sha256'] == candidate['sha256'] and b['partition_sha256'] == expected_b,
                'Authenticated slot identity')
        return {'A': a, 'B': b}

    partitions = read_slots(parent)
    trial['arm_trial'](arch, parent, folder/'trial.qcow2', evidence, rescue, slot='A')
    print(arch, 'fault armed on signed A; original trial counters verified', flush=True)

    def recovered(ui):
        signed['identity'](ui, '1.3.12', 'B')
        ui.q.key('esc')
        if ui.out.name == 'fallback':
            require(signed['snapshot'](ui, 'recovered-backups') == before, 'Recovered backup mismatch')

    for phase, ancestor, order in [('fallback', 'trial', ['A', 'B']), ('cold-boot', 'fallback', ['B'])]:
        fault = phase == 'fallback'
        signed['session']['desktop']['exercise'](
            arch, 'desktop', phase, ancestor, 'reboot', location=(disks, logs),
            expected_version='1.3.12', expected_slot='B', failed_trial='1.3.13' if fault else None,
            qa_serial_setup=signed['gate']['pressure']['restore_boot'] if fault else None, workflow=recovered)
        trace = (evidence / phase / 'boot.log').read_text()
        require(re.findall(r'GRUB_SELECT slot=([AB])', trace) == order, 'Boot selection order')
        require(trace.count('reboot: Restarting system') == int(fault) and
                trace.count('HEALTH_FAILED slot=A version=1.3.13 reboot_for_bootloader_fallback=1') == int(fault)
                and 'HEALTHY slot=A' not in trace and 'CONFIRM_MARKED slot=A' not in trace,
                'Rejected unconfirmed trial')
        for marker in ('CONFIRM_MARKED slot=B', 'HEALTHY slot=B version=1.3.12', 'LOGIN_ACTIVE', 'reboot: Power down'):
            require(marker in trace, marker)
        print(arch, phase, 'verified', flush=True)
    require(read_slots(folder/'cold-boot.qcow2') == partitions, 'Partitions changed')
    record = dict(architecture=arch, failed='1.3.13 A', recovered='1.3.12 B', next_cold_boot='1.3.12 B',
                  baseline=str(prior/'install/before.json'), matched_backups={k:v['sha256'] for k,v in before.items()},
                  slots=partitions, staged_parent=str(parent))
    (evidence/'result.json').write_text(json.dumps(record, indent=2)+'\n')


def report():
    lines = ['ZunoOS 1.3.13 | Automatic rollback after a failed slot A trial', '9 December 2026', '',
             'Each QEMU test started on a fresh child of the frozen disk from the signed desktop picker installation, before the first A boot. The QA fixture masked zuno-session.service only on A and checked that the GRUB order and trial counters were unchanged. The tester supplied the ordinary encrypted-state unlocks. No slot-selection or reboot command was sent during fallback.', '']
    for arch in release['arches']:
        result = read(logs/arch/'result.json')
        lines += [arch+' QEMU: PASS', 'A selected, 1.3.13 health check failed, one guest-initiated reboot, B selected and confirmed healthy on 1.3.12 revision 2. Graphical login succeeded. A subsequent cold boot selected B directly.',
                  'SHA-256 matched before update, after staging on B, and on recovered B:']
        for name, digest in result['matched_backups'].items():
            lines.append('  '+digest+'  '+name)
        lines.append('')
    lines += ['Both root partitions matched their pre-fault readbacks. A matched the 1.3.13 signed payload and B matched the authenticated 1.3.12 revision 2 partition. The original boot configuration was restored after automatic fallback for the final ordinary cold boot.',
              'The check covers the desktop-session health failure. Physical ARM64 testing remains pending.']
    (logs/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums = logs/'Evidence-SHA256SUMS'
    paths = sorted(p for p in logs.rglob('*') if p.is_file() and p != sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(logs)}\n' for p in paths))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=logs,check=True)
    print(len(paths),'evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    if sys.argv[1:] == ['report']:
        report()
    elif sys.argv[1:] in (['amd64'], ['arm64']):
        qualify(sys.argv[1])
    else:
        raise SystemExit('Specify amd64, arm64, or report')
