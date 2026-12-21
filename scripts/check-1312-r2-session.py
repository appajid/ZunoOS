"""Exercise the ordinary graphical session on confirmed revision 2 slot B."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import time

from test_desktop import chord

scripts = Path(__file__).resolve().parent
retry = runpy.run_path(str(scripts / 'retry-clean-package-1312-r2.py'))
desktop = runpy.run_path(str(scripts / 'fresh-apps-ui.py'))
release = retry['release']
package = release['package']
bulk = package.parent / 'ZunoOS-1312-r2-session'
reports = release['evidence'] / 'session'
require = release['require']


def authenticated_slot_b_digest(arch):
    index = package / 'release-index.json'
    r = release['r']
    require(release['sha'](index) == 'be1985ce2547689828b376afd13bb779e216df7b40904c6d9b1340a17e245cb4', 'Reviewed index')
    r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), (package / 'release-index.cms').read_bytes(),
                                     release['trust'], release['enrollment'])
    inventory = package / 'inventory/source-inventory.json'
    entries = {item['path']: item['sha256'] for item in json.loads(index.read_bytes())['artifacts']}
    require(release['sha'](inventory) == entries['inventory/source-inventory.json'], 'Authenticated inventory')
    return json.loads(inventory.read_bytes())['architectures'][arch]['root_readback']['partition_sha256']


def graphical_session(keys, version):
    def session(ui):
        def submit(value, marker):
            ui.type_text(value)
            ui.event(marker, lambda: ui.q.key('ret'))

        def authenticate():
            submit(keys['login'], 'LOGIN_ACTIVE')
            ui.guest.wait('ZUNO_A22 FADE_IN_COMPLETE', timeout=60)

        def refuse(label):
            start = ui.guest.log.stat().st_size
            submit('wrong123', 'AUTH_DENIED')
            ui.snap(label)
            trace = ui.guest.log.read_bytes()[start:]
            require(b'LOGIN_ACTIVE' not in trace and b'ZUNO_M110 UNLOCKED' not in trace, 'Unexpected authentication')
            ui.q.key('esc')

        ui.event('LOCK_MAPPED', lambda: chord(ui.q, 'meta_l', 'l'))
        refuse('locked-refusal')
        authenticate()
        chord(ui.q, 'alt', 'f')
        ui.q.key('end')
        ui.event('SESSION_LOGOUT', lambda: ui.q.key('ret'))
        ui.guest.wait('CLEANUP_COMPLETE', timeout=60)
        ui.guest.wait('GREETER_FRAME', timeout=60)
        refuse('greeter-refusal')
        authenticate()
        ui.event('SYSTEM_SNAPSHOT valid=1', lambda: ui.q.key('f12'))
        require(f'version={version} slot=B' in ui.guest.wait('\n').decode(), 'Session identity')
        require(f'{version} | slot B' in ui.snap('system'), 'Visible version and slot')
        ui.q.key('esc')
        time.sleep(.5)

    return session


def run(arch, attempt):
    index = package / 'release-index.json'
    expected = authenticated_slot_b_digest(arch)
    parent = retry['bulk'] / arch / 'retry-B.qcow2'
    require(parent.is_file() and not parent.stat().st_mode & 0o222, 'Frozen retry disk')
    label = f'session-{attempt}'
    directory = bulk / arch
    directory.mkdir(exist_ok=True, parents=True)
    (reports / arch).mkdir(exist_ok=True, parents=True)
    out = reports / arch / label
    keys = json.loads((scripts.parent / 'config/c2-credentials.local.json').read_text())[arch]

    desktop['exercise'](arch, 'desktop', label, str(parent.with_suffix('')), 'reboot', location=(bulk, reports),
                        workflow=graphical_session(keys, '1.3.12'), expected_slot='B', expected_version='1.3.12')
    log = (out / 'boot.log').read_text()
    require(re.findall(r'GRUB_SELECT slot=([AB])', log) == ['B'] and 'HEALTH_FAILED' not in log, 'Boot health')
    require('reboot: Power down' in log, 'Orderly shutdown')
    digest = retry['rollback']['trial']['hash_root'](directory / (label + '.qcow2'), directory, 0, 'B')
    require(digest['bytes'] == 2**30 and digest['partition_sha256'] == expected, 'Signed slot readback')
    result = dict(architecture=arch, index_sha256=release['sha'](index), slot_B_sha256=expected,
                  checks=['cold boot on B', 'graphical login', 'lock', 'incorrect unlock refused', 'unlock',
                          'logout cleanup', 'greeter', 'incorrect login refused', 'fresh login', 'System details', 'shutdown'])
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(arch, 'passed ordinary session lifecycle', flush=True)


def summarize(attempt):
    lines = ['ZunoOS 1.3.12 revision 2 • Graphical session after a recovered update',
             '', '7 December 2026', '']
    evidence = []
    for arch in release['arches']:
        folder = reports / arch / f'session-{attempt}'
        result = json.loads((folder / 'result.json').read_bytes())
        trace = (folder / 'boot.log').read_text()
        sessions = re.findall(r'start-weston\[(\d+)\]: ZUNO_M8 LOGIN_ACTIVE', trace)
        require(len(sessions) == 3 and sessions[0] == sessions[1] and sessions[2] != sessions[1],
                'Expected original session on unlock and new session on relogin')
        require(trace.count('ZUNO_M8 AUTH_DENIED') == 2 and 'CLEANUP_COMPLETE restart=1' in trace,
                'Expected both refusals and cleanup')
        lines.extend([f'{arch} QEMU   PASS', f'Signed slot B SHA-256  {result["slot_B_sha256"]}', ''])
        evidence.extend(p for p in folder.iterdir() if p.is_file())
    lines.extend(['Each run used a disposable copy of the confirmed slot B disk from the clean-install rollback and retry.',
                  'Both guests cold booted 1.3.12 B, accepted graphical login, locked, refused an incorrect password,',
                  'and unlocked the same session with the correct password. Logout completed session cleanup and',
                  'returned to the greeter. The greeter refused an incorrect password. Correct login started a new',
                  'desktop process. System details displayed 1.3.12 | slot B, and graphical shutdown completed.',
                  'The full 1 GiB slot B on each disk matched its reference in the authenticated release inventory.',
                  '', 'The tests used 2 vCPUs and 1536 MiB per VM (x86-64 BIOS/TCG and ARM64 UEFI/HVF).',
                  'This gate covers the ordinary single-account graphical session. Beta admission is open.',
                  'Physical ARM64 testing remains pending.', '', 'Release-index SHA-256  ' + result['index_sha256']])
    report = reports / 'Verified-results.txt'
    report.write_text('\n'.join(lines) + '\n')
    evidence.append(report)
    sums = reports / 'Evidence-SHA256SUMS'
    sums.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(evidence)))
    subprocess.run(['shasum', '-a', '256', '--quiet', '-c', sums.name], cwd=reports, check=True)
    print(f'{len(evidence)} evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=['amd64', 'arm64', 'summarize'])
    parser.add_argument('attempt', type=int)
    args = parser.parse_args()
    if args.arch == 'summarize':
        summarize(args.attempt)
    else:
        run(args.arch, args.attempt)
