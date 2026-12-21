"""Reconcile the signed install receipts, guest boot trace and document recovery."""
import hashlib
import json
import re
from pathlib import Path

build=(Path(__file__).resolve().parents[1]/'build').resolve()
signed=build/'mousepad-ab-r1'
out=build/'mousepad-auto-rollback-r1'


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    bundles=read(signed/'signed-bundle-verification.json')['architectures']
    results={}
    for arch,series in (('amd64','r2'),('arm64','r4')):
        work=out/arch
        source=signed/arch
        accepted=work/'automatic-accepted.json'
        rec=read(accepted)
        evidence=accepted.resolve().parent
        runtime=read(evidence/'runtime.json')
        install=read(source/'install-accepted.json')
        prior=read(build/'native-linux-app-r1'/arch/f'{series}-install/pass.json')
        proof=bundles[arch]
        assert rec['phase']=='automatic' and rec['slot']=='A' and rec['version']=='1.3.1'
        assert rec['architecture']==runtime['architecture']==arch
        assert runtime['boot_sequence']==['B','A'] and runtime['guest_restarts']==1
        assert runtime['failed_trial_version']=='1.3.3'
        assert rec['document']==prior['document'] and rec['document_sha256']==install['document_sha256']==prior['saved_sha256']
        assert rec['state_uuid']==install['state_uuid']==prior['state_uuid']
        assert rec['boot_id']!=install['boot_id']
        assert rec['root_sha256']==install['root_sha256']==prior['root_sha256']
        assert rec['package_sha256']==prior['package_sha256'] and rec['elf_machine']==prior['elf_machine']
        assert rec['retained_b_sha256']==install['installed_root_sha256']==digest(source/'root.squashfs')
        assert rec['bundle_sha256']==install['bundle_sha256']==proof['bundle_sha256']
        assert digest(signed/'public-signatures'/f'{arch}-update.cms')==proof['cms_sha256']
        assert digest(source/'update-manifest.raucm')==proof['manifest_sha256']==install['manifest_sha256']
        prepare=(work/'prepare.log').read_text(errors='replace')
        assert all(token in prepare for token in ('ORDER=B A','B_TRY=0','grubenv: OK','PREPARE_RC=0!'))
        serial=evidence/'desktop.serial.log'
        assert digest(serial)==runtime['serial_sha256']
        log=serial.read_bytes()
        assert re.findall(rb'ZUNO_M9 GRUB_SELECT slot=([AB])',log)==[b'B',b'A']
        marks=[b'GRUB_SELECT slot=B',b'HEALTH_FAILED slot=B version=1.3.3 reboot_for_bootloader_fallback=1',
               b'reboot: Restarting system',b'GRUB_SELECT slot=A',b'CONFIRM_MARKED slot=A',
               b'HEALTHY slot=A version=1.3.1',b'ZUNO_NATIVE_MOUSEPAD launch']
        cursor=0
        for mark in marks:
            cursor=log.index(mark,cursor)+len(mark)
        assert b'CONFIRM_MARKED slot=B' not in log and b'HEALTHY slot=B' not in log
        assert log.count(b'reboot: Restarting system')==log.count(b'HEALTH_FAILED slot=B')==1
        assert {'A_OK=1','A_TRY=0','B_TRY=1'}<=set(rec['grubenv'].splitlines())
        screenshot=evidence/'reopened-document.png'
        assert digest(screenshot)==runtime['screenshots']['reopened-document']['png_sha256']
        results[arch]=dict(boot_sequence=['B 1.3.3 failed','A 1.3.1 healthy'],document=rec['document'],
                           original_file_sha256=prior['saved_sha256'],reopened_file_sha256=rec['document_sha256'],
                           package_sha256=rec['package_sha256'],state_uuid=rec['state_uuid'],
                           signed_b_root_sha256=rec['retained_b_sha256'],bundle_sha256=rec['bundle_sha256'],
                           serial_log=str(serial.relative_to(out)),serial_sha256=runtime['serial_sha256'],
                           screenshot=str(screenshot.relative_to(out)),screenshot_sha256=digest(screenshot))
    lines=['ZunoOS 1.3.3 automatic rollback | Mousepad recovery in QEMU','',
           'PASS on x86-64 and ARM64. A failed slot B trial triggered a guest reboot. GRUB selected slot A, ZunoOS 1.3.1 confirmed it healthy, and Mousepad reopened the saved document on that recovery boot. The original and reopened file hashes matched on both guests.',
           '', 'Method',
           'Each trial used a disposable overlay of the disk from its verified signed 1.3.3 installation. The fixture added a slot-B-only kernel parameter to withhold the desktop session. Its checksum check confirmed the bootloader environment stayed intact during preparation, with B selected first and both slots eligible.',
           'Each guest ran continuously through B failure, restart and A recovery. The controller supplied the test disk unlock at each encrypted boot. ZunoOS handled restart and slot selection. The serial trace records one B failure, no B health confirmation, one guest restart, selection and confirmation of A, and the graphical Mousepad launch.',
           'On the recovered desktop the test opened the original path through Mousepad. It checked the visible document, the native process architecture, the encrypted state volume identity, the app package digest and the file digest before and after reopening. Installer media was detached. A readback of slot B still matched the signed payload.',
           '', 'Results']
    for arch,result in results.items():
        lines.extend([arch+'  B 1.3.3 failed → A 1.3.1 healthy → Mousepad reopened '+result['document'],
                      'Original and recovered SHA-256 '+result['original_file_sha256'],
                      'Serial evidence '+result['serial_log'],'Recovered desktop '+result['screenshot'],''])
    lines.append('Scope: desktop-session boot health failure in QEMU. Physical ARM64 testing pending.')
    for name,content in [('Verification.txt','\n'.join(lines)),('verified-results.json',json.dumps(dict(architectures=results,physical_arm64='pending'),indent=2))]:
        target=out/name
        target.write_text(content+'\n')
        assert target.read_text()==content+'\n'
    print(lines[2])


if __name__=='__main__':
    main()
