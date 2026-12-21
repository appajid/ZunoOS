#!/usr/bin/env python3
"""Verify the bounded A3.2 integration result and evaluate release admission."""
import hashlib
import json
from pathlib import Path

from PIL import Image
from release_readiness import CORE, TRACKS, evaluate


ROOT = Path('evidence/a3.2-integrated-r1')
CANDIDATE = 'zunoos-a32-integrated-r1-engineering'


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def grubenv(path):
    return dict(line.split('=', 1) for line in path.read_text().splitlines())


def verify():
    c1 = load('evidence/c1-r1/verified-results.json')
    c2 = load('evidence/c2-r1/verified-results.json')
    c3 = load('evidence/c3-desktop-r1/verified-results.json')
    schema = load('evidence/c3-r1/schema-r1/verified-results.json')
    assert c1['C1_engineering_exit'] and c3['C3_desktop'] == 'verified'
    assert schema['result'] == 'all six schema cases passed'
    results = {}
    for arch in ('amd64', 'arm64'):
        media = load(ROOT / f'{arch}-media.json')
        source = load(f'evidence/c2-r1/{arch}-corrected-template.json')
        c2_arch = c2['architectures'][arch]
        assert c2_arch['media_sha256'] == media['retained_rescue_sha256']
        assert c2_arch['template_sha256'] == source['template_sha256'] == media['retained_template_sha256']
        assert c2_arch['recovered_B_cold_desktop']['expected_healthy_slot'] == 'B'
        c1_arch = c1['architectures'][arch]
        for slot, detail in source['slots'].items():
            assert c1_arch['ordinary_roots'][slot]['sha256'] == detail['root_sha256']
            assert media['complete_slot_sha256'][slot] == detail['full_slot_sha256']
        assert c1_arch['ordinary_QA_agent_absent'] and c1_arch['actual_worker_refusals'] == 9
        assert c1_arch['fallback_retry_and_reboot'] == 'passed'
        assert media['grub_config_source_sha256'] == sha('config/updates/grub.cfg')
        installed = load(ROOT / f'{arch}-installed-slots.json')
        assert installed['primary_and_backup_gpt_valid']
        assert media['complete_slot_sha256'] == installed['complete_slot_sha256']

        rescue = load(ROOT / f'{arch}-rescue-runtime.json')
        rescue_log = ROOT / f'{arch}-rescue.serial.log'
        assert rescue['architecture'] == arch and rescue['physical_ARM64'] == 'pending'
        assert rescue['rescue_sha256'] == media['rescue_sha256']
        assert rescue['template_sha256'] == media['template_sha256']
        assert rescue['serial_sha256'] == sha(rescue_log)
        assert rescue['operator_sha256'] == sha('tests/a32-integrated-r1/operator-checks.sh')
        raw = rescue_log.read_bytes()
        sequence = (
            b'A32_STALE_PIN_REFUSED', b'M12_INSTALL_COMPLETE',
            b'STATE_SCHEMA=1', b'STATE_SCHEMA=99', b'A32_EXPLICIT_SCHEMA_RESTORED',
            b'A32_INTEGRATED_INSTALL_PASS', b'reboot: Power down',
        )
        position = 0
        for marker in sequence:
            position = raw.index(marker, position) + len(marker)

        desktop = load(ROOT / arch / 'runtime.json')
        assert desktop['architecture'] == arch and desktop['physical_ARM64'] == 'pending'
        assert desktop['controller_sha256'] == sha('scripts/run-c3-desktop-r2.py')
        serial = ROOT / arch / 'desktop.serial.log'
        assert desktop['serial_sha256'] == sha(serial)
        raw = serial.read_bytes()
        position = 0
        for marker in (b'STATE_SCHEMA_ACCEPTED schema=1', b'GRUB_SELECT slot=A',
                       b'M12_ENCRYPTED_STATE_UNLOCKED', b'HEALTHY slot=A version=1.0.0 frame=1 rust_ipc=1 persistent_data=1 root_ro=1 builtin_verified=true',
                       b'AUTH_DENIED', b'LOGIN_ACTIVE', b'DOCUMENT_OPEN bytes=16', b'LOCK_MAPPED',
                       b'SESSION_LOGOUT', b'CLEANUP_COMPLETE', b'reboot: Power down'):
            position = raw.index(marker, position) + len(marker)
        for label in ('greeter', 'desktop', 'recovered-note'):
            shot = ROOT / arch / f'{label}.png'
            assert sha(shot) == desktop['screenshots'][label]['png_sha256']
            with Image.open(shot) as image:
                assert image.size == (1024, 768)

        unknown = load(ROOT / f'{arch}-unknown-schema.json')
        unknown_log = ROOT / f'{arch}-unknown-schema.serial.log'
        assert unknown['architecture'] == arch and unknown['serial_sha256'] == sha(unknown_log)
        raw = unknown_log.read_bytes()
        assert b'UNSUPPORTED_STATE_SCHEMA schema=99 recovery_media_required=1' in raw
        assert not any(marker in raw for marker in (b'GRUB_SELECT', b'Enter passphrase'))
        stopped = ROOT / f'{arch}-post-shutdown-grubenv.txt'
        state = {'ORDER': 'A B', 'A_OK': '1', 'A_TRY': '0', 'B_OK': '0', 'B_TRY': '0', 'STATE_SCHEMA': '1'}
        assert grubenv(stopped) == state
        assert grubenv(ROOT / f'{arch}-unknown-schema-grubenv.txt') == {**state, 'STATE_SCHEMA': '99'}
        results[arch] = {
            'media': media, 'rescue': rescue, 'desktop': desktop, 'schema_99_refusal': unknown,
            'stopped_grubenv_sha256': sha(stopped), 'C1_retained_worker_refusals': 9,
            'C2_retained_recovered_B_version': '1.1.0',
        }
    decisions = {}
    for track, architectures in TRACKS.items():
        gates = [{'id': gate, 'status': 'bounded' if gate in {'install-recovery', 'trust-updates'} else 'pending'}
                 for gate in sorted(CORE | {'physical-amd64', 'physical-arm64', 'alpha-feedback'})]
        dossier = {'schema': 1, 'candidate_id': CANDIDATE, 'track': track,
                   'architectures': sorted(architectures), 'gates': gates}
        decision = evaluate(dossier, ROOT, track, CANDIDATE)
        assert decision['admission'] == 'blocked' and not decision['production_approval']
        decisions[track] = decision
    return {'candidate_id': CANDIDATE, 'A3_2_engineering': 'verified in QEMU',
            'architectures': results, 'whole_release_admission': decisions, 'physical_ARM64': 'pending'}


if __name__ == '__main__':
    print(json.dumps(verify(), indent=2))
