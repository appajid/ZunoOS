from pathlib import Path
import hashlib,json
E=Path('evidence/c3-r1')
secrets=[value for rec in json.loads(Path('config/c2-credentials.local.json').read_text()).values() for value in rec.values() if isinstance(value,str) and value]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for arch in ('amd64','arm64'):
    for case in ('missing-env','invalid-env'):
        text=(E/f'{arch}-{case}.serial.log').read_text(errors='replace')
        assert 'ZUNO_M9 NO_BOOTABLE_SLOT recovery_media_required=1' in text,(arch,case)
    for case in ('missing-restored','invalid-restored'):
        text=(E/f'{arch}-{case}.serial.log').read_text(errors='replace')
        assert 'ZUNO_M9 GRUB_SELECT slot=A' in text,(arch,case)
    no_slot=json.loads((E/f'{arch}-no-eligible-slot.json').read_text())
    assert no_slot['result'].startswith('verified') and no_slot['physical_ARM64']=='pending'
    assert no_slot['serial_sha256']==sha(E/f'{arch}-no-eligible-slot.serial.log')
    assert 'ZUNO_M9 NO_BOOTABLE_SLOT recovery_media_required=1' in (E/f'{arch}-no-eligible-slot.serial.log').read_text(errors='replace')
    rescue=json.loads((E/f'{arch}-independent-rescue-runtime.json').read_text())
    rescue_log=E/f'{arch}-independent-rescue.serial.log' if arch=='arm64' else E/'amd64-independent-r2-retry1.serial.log'
    assert rescue['missing_and_malformed_grubenv_restored_inside_independent_rescue']=='passed'
    assert rescue['serial_sha256']==sha(rescue_log)
    for marker in ('C3_RESCUE_SCHEMA1_BACKUP_VERIFIED','C3_MISSING_BOOT_STATE_RESTORED_IN_RESCUE','C3_INVALID_BOOT_STATE_RESTORED_IN_RESCUE','C2_ACCOUNT_FILE_STATE_PRESERVED','C2_INDEPENDENT_MATRIX_PASS'):
        assert marker in rescue_log.read_text(errors='replace'),(arch,marker)
    ordinary=json.loads((E/f'{arch}-restored-A-ordinary-boot-r4.json').read_text())
    assert ordinary['result'].startswith('verified A selected')
    assert ordinary['health_marker_observed'] is False
    assert ordinary['serial_sha256']==sha(E/f'{arch}-restored-A-ordinary-boot-r4.serial.log')
    boot= (E/f'{arch}-restored-A-ordinary-boot-r4.serial.log').read_text(errors='replace')
    assert 'ZUNO_M9 GRUB_SELECT slot=A' in boot and 'M12_ENCRYPTED_STATE_UNLOCKED' in boot
    assert 'NO_BOOTABLE_SLOT' not in boot
    for log in E.glob(f'{arch}-*.serial.log'):
        body=log.read_text(errors='replace')
        assert all(secret not in body for secret in secrets),log
print('C3_PARTIAL_EVIDENCE_VERIFY_PASS')
