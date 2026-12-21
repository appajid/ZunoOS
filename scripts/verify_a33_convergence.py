"""Verify the published hashes and results from the real slot and rescue boots."""
import hashlib
import json
from pathlib import Path


EVIDENCE = Path('evidence/a3.3-convergence-r1')


def read(path):
    return json.loads(path.read_text())


def logs(expected):
    chunks = []
    for name, digest in expected.items():
        data = (EVIDENCE / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest
        assert b'reboot: Power down' in data and b'HEALTH_FAILED' not in data
        chunks.append(data)
    return b'\n'.join(chunks)


def verify():
    key_policy = read(EVIDENCE / 'key-policy-audit.json')
    assert key_policy['encrypted_private_keys'] == 6
    for role in ('update', 'rescue'):
        phases = key_policy['roles'][role]
        assert phases['overlap']['ca_sha256'] == phases['retired']['ca_sha256']
        assert phases['overlap']['crl_sha256'] != phases['retired']['crl_sha256']
        assert phases['overlap']['leaf_status'] == dict.fromkeys(('old', 'new'), 'verified')
        assert phases['retired']['leaf_status'] == {'old': 'certificate revoked', 'new': 'verified'}
    results = {}
    for arch in ('amd64', 'arm64'):
        slots = read(EVIDENCE / f'{arch}-slots.json')
        rescue = read(EVIDENCE / f'{arch}-rescue.json')
        gate = read(EVIDENCE / f'{arch}-rescue-gate.json')
        audit = read(EVIDENCE / f'{arch}-stopped-audit.json')
        grubenv = EVIDENCE / f'{arch}-stopped-grubenv.txt'
        state = dict(line.split('=', 1) for line in grubenv.read_text().splitlines())
        assert state == {'STATE_SCHEMA': '1', 'ORDER': 'A B',
                         'A_OK': '1', 'A_TRY': '0', 'B_OK': '1', 'B_TRY': '0'}
        signing = read(EVIDENCE / f'{arch}-signatures.json')
        assert all(row['architecture'] == arch for row in (slots, rescue, gate, audit, signing))
        assert not signing['private_keys_exported']
        assert slots['actual_installations'] == ['A to B', 'B to A']
        assert audit['primary_backup_GPT_valid']
        assert audit['slot_payload_sha256'] == dict.fromkeys(('A', 'B'), audit['retired_root_sha256'])
        raw = logs(slots['logs'])
        assert raw.count(b'A33_PREFLIGHT slot=A phase=overlap signer=old exit=0') == 1
        assert raw.count(b'A33_PREFLIGHT slot=A phase=overlap signer=new exit=0') == 1
        assert raw.count(b'A33_PREFLIGHT slot=A phase=overlap signer=rescue-role exit=2') == 1
        assert raw.count(b'INSTALL_WORKER_COMPLETE verified_exit=0') == 2
        assert raw.count(b'TRUST_REFUSED inactive_slot_untouched=1') == 4
        signed = audit['signed_manifest_sha256'].encode()
        assert raw.count(b'manifest_sha256=' + signed + b' payload_verity=1') == 2
        for slot in (b'A', b'B'):
            assert raw.count(b'GRUB_SELECT slot=' + slot) >= 2
            assert raw.count(b'HEALTHY slot=' + slot + b' version=1.2.0') == 2
            prefix = b' slot=' + slot + b' phase=retired signer='
            assert raw.count(b'A33_PREFLIGHT' + prefix + b'old exit=2') == 2
            assert raw.count(b'A33_PREFLIGHT' + prefix + b'new exit=0') == 2
            assert raw.count(b'A33_WORKER' + prefix + b'old exit=1') == 2
        assert not rescue['network_or_host_shares']
        for phase, record in rescue['policies'].items():
            raw = logs(record['logs'])
            expected = {'old': 0 if phase == 'overlap' else 2, 'new': 0, 'update-role': 2, 'wrong-arch': 2}
            assert record['signer_exit_codes'] == expected
            for signer, code in expected.items():
                assert f'A33_RESCUE signer={signer} exit={code}'.encode() in raw
            pin = signing['rescue_pin_document_sha256'].encode()
            assert raw.count(b' sha256=' + pin) == sum(code == 0 for code in expected.values()) + 1
            assert b'Usage: zuno-provision' in raw and b'Disk unlock:' not in raw
        raw = logs(gate['logs'])
        assert gate['revoked_signer_exit'] == gate['empty_crl_exit'] == 2
        assert raw.index(b'A33_RESCUE_GATE revoked exit=2') < raw.index(b'A33_RESCUE_GATE empty-crl exit=2')
        assert raw.index(b'A33_RESCUE_GATE empty-crl exit=2') < raw.index(b'Usage: zuno-provision')
        assert raw.count(b'Usage: zuno-provision') == 1 and b'Disk unlock:' not in raw
        results[arch] = {'slots': slots, 'rescue': rescue, 'rescue_gate': gate,
                         'audit': audit, 'signing': signing,
                         'boot_state': state, 'boot_state_sha256': hashlib.sha256(grubenv.read_bytes()).hexdigest()}
    return {'result': 'A3.3 signer convergence verified in QEMU',
            'architectures': results, 'key_policy': key_policy, 'physical_ARM64': 'pending',
            'managed_custody': 'pending', 'authenticated_CA_replacement': 'pending'}


if __name__ == '__main__':
    print(json.dumps(verify(), indent=2))
