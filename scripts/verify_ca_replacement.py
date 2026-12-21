"""Re-derive the CA replacement result from immutable manifests and runtime logs."""
import hashlib
import json
from pathlib import Path


ROOT = Path('evidence/a3.3-ca-replacement-r1')


def read(name):
    return json.loads((ROOT / name).read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def logs(record):
    checked = {}
    for name, digest in record['logs'].items():
        path = ROOT / name
        raw = path.read_bytes()
        assert sha(raw) == digest
        assert b'reboot: Power down' in raw and b'HEALTH_FAILED' not in raw
        checked[name] = raw
    return checked


def verify():
    archived = {}
    for arch in ('amd64', 'arm64'):
        slots = read(f'{arch}-slots.json')
        rescue = read(f'{arch}-rescue.json')
        signing = read(f'{arch}-update-signing.json')
        rescue_signing = read(f'{arch}-rescue-signing.json')
        template = read(f'{arch}-rescue-template-audit.json')
        disk = read(f'{arch}-stopped-audit.json')
        grubenv = ROOT / f'{arch}-stopped-grubenv.txt'
        assert all(row['architecture'] == arch for row in (slots, rescue, signing, rescue_signing, template, disk))
        state = dict(line.split('=', 1) for line in grubenv.read_text().splitlines())
        assert state == {'STATE_SCHEMA': '1', 'ORDER': 'A B',
                         'A_OK': '1', 'A_TRY': '0', 'B_OK': '1', 'B_TRY': '0'}
        assert slots['successive_installs'] == ['A to B', 'B to A']
        assert slots['separate_cold_boots'] == 3 and rescue['independent_media']
        assert disk['primary_and_backup_GPT_valid'] and template['primary_and_backup_GPT_valid']
        assert disk['root_payloads'] == dict.fromkeys(('A', 'B'), signing['root_sha256'])
        assert template['root_payloads'] == dict.fromkeys(('A', 'B'), template['embedded_root_sha256'])
        assert template['template_sha256'] == rescue_signing['replacement_template_sha256']
        assert rescue['authorized_media_sha256'] == rescue_signing['replacement_media_sha256']
        section = logs(slots)
        first = section[f'{arch}-slots-01.serial.log']
        assert first.count(b'CA_QA_DONE slot=A phase=old command=REJECT') == 4
        assert first.count(b'REFUSED bootstrap-binding') == 2 and b'REFUSED file-open' in first
        whole = b'\n'.join(section.values())
        assert whole.count(b'INSTALL_WORKER_COMPLETE verified_exit=0') == 2
        assert whole.count(b'TRUST_REFUSED inactive_slot_untouched=1') == 8
        manifest = signing['manifests']['bridge'].encode()
        assert whole.count(b'BOOTSTRAP_UPDATE_AUTHORIZED manifest_sha256=' + manifest) == 2
        assert whole.count(b'ZUNO_TRUST VERIFIED manifest_sha256=' + manifest + b' payload_verity=1') == 2
        for slot in (b'A', b'B'):
            assert whole.count(b'HEALTHY slot=' + slot + b' version=1.3.0') == 2
            assert whole.count(b'CA_QA_DONE slot=' + slot + b' phase=new command=CHECK') == 2
        section = logs(rescue)
        old = section[f'{arch}-rescue-old.serial.log']
        new = section[f'{arch}-rescue-new.serial.log']
        assert b'CA_REPLACEMENT_RESCUE_MEDIA_VERIFIED sha256=' + rescue['authorized_media_sha256'].encode() in old
        for case in (b'self', b'wrong-arch', b'wrong-digest'):
            assert b'CA_RESCUE ' + case + b' exit=2' in old
        for raw, own, other in ((old, b'old', b'new'), (new, b'new', b'old')):
            assert b'CA_RESCUE pin=' + own + b' exit=0' in raw
            assert b'CA_RESCUE pin=' + other + b' exit=2' in raw
            assert b'CA_RESCUE pin=update-role exit=2' in raw
            assert raw.count(b'ZUNO_TRUST RESCUE_PIN_VERIFIED') == 2
            assert b'Usage: zuno-provision' in raw and b'Disk unlock:' not in raw
        pin_document = f'ZUNO_RESCUE_PIN_V1\n{arch} {template["template_sha256"]}\n'.encode()
        assert new.count(b' sha256=' + sha(pin_document).encode()) == 2
        archived[arch] = {'slots': slots, 'rescue': rescue, 'update_signing': signing,
                          'rescue_signing': rescue_signing, 'template': template,
                          'stopped_slot_audit': disk, 'boot_state_sha256': sha(grubenv.read_bytes())}
    keys = read('public-authorities.json')
    assert keys['encrypted_keys'] == 10
    assert len({row['ca_sha256'] for row in keys['roles'].values()}) == 5
    return {'result': 'authenticated CA replacement verified in QEMU', 'architectures': archived,
            'public_authorities': keys, 'physical_ARM64': 'pending', 'managed_key_custody': 'pending'}


if __name__ == '__main__':
    print(json.dumps(verify(), indent=2))
