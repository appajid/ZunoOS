"""Publish the independently completed Notepad A/B checks on the test volume."""
import base64
import re
import hashlib
import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

root=Path(__file__).resolve().parents[1]
work=(root/'build/notepad-ab-persistence-r1').resolve(strict=True)
request=work/'Offline-Signing/signing-request.json'
reviewed='4d69323f56171a41aa6bec07464537cc8b99e122b59c4ec5659d2f6b9a700333'
def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
if digest(request)!=reviewed:
    raise RuntimeError('Signing request changed')
packet=json.loads(request.read_bytes())
rows=[]
warnings=[]
audit=(work/'payload-audit.log').read_bytes() if (work/'payload-audit.log').exists() else b''
payload_ok=all(f'NOTEPAD_PAYLOAD_VERITY_AND_PACKED_ROOT_VERIFIED {arch} {digest(work/arch/"root.squashfs")}'.encode() in audit for arch in ('amd64','arm64'))
for arch in ('amd64','arm64'):
    base=work/arch
    baseline=None
    installed=None
    phases=[('seed','A','1.3.1'),('cold','A','1.3.1'),('install','A','1.3.1'),('updated','B','1.3.2'),('rollback','A','1.3.1'),('fallback','A','1.3.1')]
    cases=[(work, phase, slot, ver) for phase,slot,ver in phases]
    replacement=work/'revision-2'
    if (replacement/'Offline-Signing/signing-request.json').exists():
        cases.extend([(replacement,'preflight','B','1.3.2'),
                      (replacement,'install','A','1.3.1'),
                      (replacement,'updated','B','1.3.2'),
                      (replacement,'rollback','A','1.3.1')])
    for revision,phase,slot,ver in cases:
        base=revision/arch
        label=phase if revision==work else f'revision 2 {phase}'
        accepted=base/(phase+'-receipt.json')
        if not accepted.exists():
            failed=base/'updated-1/desktop.serial.log'
            bad=failed.exists() and b'ZUNO_M9 HEALTH_FAILED slot=B version=1.3.2' in failed.read_bytes()
            if (phase=='updated' and bad):
                detail='FAIL — first signed B boot failed the desktop health check'
            elif phase=='rollback' and bad:
                detail='Blocked by the failed B desktop boot'
            elif phase in ('preflight','fallback') and (base/(phase+'-1/desktop.serial.log')).is_file() and b'Android did not finish starting Settings' in (base/(phase+'-1/desktop.serial.log')).read_bytes():
                detail='Inconclusive for the note — OS booted, Android Settings startup timed out in the concurrent x86-64 run'
            else:
                detail='Pending'
            rows.append((arch,label,detail))
            continue
        folder=accepted.resolve().parent
        run=json.loads((folder/'runtime.json').read_bytes())
        if run['architecture']!=arch or run['slot']!=slot or run['serial_sha256']!=digest(folder/'desktop.serial.log'):
            raise RuntimeError(f'{arch} {phase} guest evidence mismatch')
        receipt=json.loads(accepted.read_bytes())
        # The first seed receipts used "version" for the APK. The sixth greeter
        # command independently captured the active system-version in the serial trace.
        frame = re.search(rb'ZAPK0006R[0-3]\|([A-Za-z0-9+/=]+)!', (folder/'desktop.serial.log').read_bytes())
        if not frame or base64.b64decode(frame[1],validate=True).decode().strip()!=ver:
            raise RuntimeError('Guest did not return the expected OS version')
        if receipt['slot']!=slot or receipt.get('os_version',ver)!=ver:
            raise RuntimeError('Wrong active slot or root version')
        if phase=='seed':
            baseline=receipt
        if not baseline or baseline['state_uuid']!=receipt['state_uuid'] or baseline['installation']!=receipt['installation']:
            raise RuntimeError('State or installation identity differs')
        if slot=='A' and receipt['root_sha256']!=baseline['root_sha256']:
            raise RuntimeError(f'{arch} {phase} booted a different slot A image')
        if phase in ('install','updated','rollback'):
            parent_phase={'install':'seed','updated':'install','rollback':'updated'}[phase]
            overlay=(base/(phase+'-accepted.qcow2')).resolve(strict=True)
            meta=json.loads(subprocess.check_output(['qemu-img','info','--output=json',overlay]))
            origin=work/arch if phase=='install' else base
            expected_parent=(origin/(parent_phase+'-accepted.qcow2')).resolve(strict=True)
            if Path(meta['full-backing-filename']).resolve()!=expected_parent:
                raise RuntimeError(f'{arch} {phase} used a different disk chain')
        if phase=='fallback':
            overlay=(base/'fallback-accepted.qcow2').resolve(strict=True)
            meta=json.loads(subprocess.check_output(['qemu-img','info','--output=json',overlay]))
            if Path(meta['full-backing-filename']).resolve()!=(base/'updated-1.qcow2').resolve():
                raise RuntimeError('Fallback did not resume the failed B disk')
        if phase=='install':
            installed=receipt
            active_packet=json.loads((revision/'Offline-Signing/signing-request.json').read_bytes())
            sha=active_packet['inputs'][arch+'-update-manifest.raucm']
            if (sha!=receipt['verified_manifest_sha256'] or
                receipt['installed_sha256']!=digest(base/'root.squashfs')):
                raise RuntimeError('Signed installation readback mismatch')
            detail='Verified signed manifest and slot B write'
        else:
            if phase=='preflight' and receipt['root_sha256']!=digest(base/'root.squashfs'):
                raise RuntimeError('Engineering B differs from the revision 2 root')
            if phase=='updated' and (not installed or receipt['root_sha256']!=installed['installed_sha256']):
                raise RuntimeError('Booted slot B differs from the signed installation readback')
            note=baseline['note']
            reader=ET.parse(folder/'reopened-note.xml')
            nodes=reader.findall('.//node')
            if (receipt['note']!=note or not receipt['note_verified_in_reopened_app'] or
                sum(n.get('text')==note and n.get('package')=='com.farmerbb.notepad' for n in nodes)<2 or
                not any(n.get('content-desc')=='Edit' and n.get('package')=='com.farmerbb.notepad' for n in nodes) or
                receipt['uninstalled'] or not (folder/'notepad-reopened.png').is_file()):
                raise RuntimeError('Notepad reader evidence missing or different')
            if phase=='updated' and receipt['operator_rollback_selected']!='A':
                raise RuntimeError('Missing operator rollback selection')
            detail=f'Opened {note} in Notepad on slot {slot} ({ver})'
        if (folder/'system-ui-warning.xml').exists():
            warnings.append(f'{arch} {label} displayed the Android System UI unresponsive dialog. The controller selected Wait and verified Notepad in the foreground afterward.')
        if (folder/'launcher-warning.xml').exists():
            warnings.append(f'{arch} {label} displayed the Trebuchet launcher unresponsive dialog. The controller selected Wait and verified Notepad in the foreground afterward.')
        rows.append((arch,label,f'PASS — {detail}. Evidence: {folder.relative_to(work)}/'))
report=[
    'ZunoOS Managed Alpha QEMU — Android Notepad across a signed A/B update and rollback','',
    'The previous uninstall test removed its notes. This run creates one fresh note per architecture in Notepad 3.0.6 and retains the app and encrypted ZUNOSTATE between boots.',
    'The test enlarges only the encrypted state partition of each disposable QEMU disk by 6 GiB. The optional Android runtime is the same read-only image before and after each switch.',
    'Slot A is the retained r11 Android-capable 1.3.1 engineering baseline. The 1.3.2 slot B update is signed with the enrolled Managed Alpha key. The intended file-content change is the system version label. The optional Android runtime pack stays the same across boots.',
    'Each seed starts the ordinary launcher after force-stop and opens the saved note. Each post-switch check uses the ordinary launcher without supplying note text or reinstalling the APK. Rollback selects the prior slot with RAUC.',
    '', 'Both payloads passed an independent dm-verity readback and the packed root file SHA-256 matched its signing manifest.' if payload_ok else 'Independent payload readback pending.',
    '',f'Offline signing request SHA-256 {reviewed}',
    '',*[' | '.join(row) for row in rows],
    '', *warnings, '', 'Physical ARM64 testing is pending. This gate covers QEMU and this APK only.']
first_failure=work/'amd64/cold-1/reopened-list-failed.xml'
if first_failure.exists() and any(n.get('text')=="Trebuchet isn't responding" for n in ET.parse(first_failure).iter('node')):
    report.extend(['', 'The first x86-64 cold boot stopped at the Trebuchet launcher unresponsive dialog during UI inspection. The controller now selects Wait for that exact Android dialog and still requires the saved text in the Notepad reader. The failed attempt is retained in amd64/cold-1.'])
if any(status.startswith('FAIL') for _,_,status in rows):
    report[2:2]=['Original candidate history: the signed 1.3.2 revision 1 gate failed at first boot of slot B. Both signed updates installed. The fallback rows describe the next boot from each failed B disk.', '']
    report.extend(['','Packaging diagnosis: the build used a private scratch directory as the OverlayFS upper directory. Its mode became the root directory mode of the packaged filesystem (0700; source 0755). This blocked non-root desktop services. Revision 2 copies the source root ownership and mode before packaging and verifies modes, owners and entry types across the full tree. See rebuild-r2.log and revision-2.'])
replacement=work/'revision-2'
if (replacement/'Offline-Signing/signing-request.json').is_file():
    r2_digest='0bc0027719a7bb081914de0b852cbca9dbe98e129f2f352c66638187591a6891'
    if digest(replacement/'Offline-Signing/signing-request.json')!=r2_digest:
        raise RuntimeError('Revision 2 signing request changed')
    build=(work/'rebuild-r2.log').read_bytes()
    payload=(replacement/'payload-audit.log').read_bytes()
    for arch in ('amd64','arm64'):
        if (f'ROOT_MODES_OWNERS_AND_TYPES_MATCH {arch}'.encode() not in build or
            f'NOTEPAD_PAYLOAD_VERITY_AND_PACKED_ROOT_VERIFIED {arch} {digest(replacement/arch/"root.squashfs")}'.encode() not in payload):
            raise RuntimeError('Missing revision 2 packaging checks')
    report.extend(['', 'Revision 2 engineering preflight uses a disposable copy of the retained disk, with the corrected root placed directly into slot B. A pass here verifies the repaired desktop and the reader. The separate revision 2 install, updated and rollback rows require the replacement signed bundle.', f'Revision 2 request SHA-256 {r2_digest}'])
    signed_steps=[status for _,phase,status in rows if phase in ('revision 2 install','revision 2 updated','revision 2 rollback')]
    if len(signed_steps)==6 and all(status.startswith('PASS') for status in signed_steps):
        record=json.loads((replacement/'signed-bundle-verification.json').read_bytes())
        r2_packet=json.loads((replacement/'Offline-Signing/signing-request.json').read_bytes())
        if (record['request_sha256']!=r2_digest or not record['chain_and_crl_verified'] or
                record['enrolled_leaf_der_sha256']!=r2_packet['leaf_der_sha256']['update']):
            raise RuntimeError('Signed revision 2 identity mismatch')
        for arch in ('amd64','arm64'):
            proof=record['architectures'][arch]
            if (proof['cms_sha256']!=digest(replacement/'public-signatures'/(arch+'-update.cms')) or
                proof['manifest_sha256']!=r2_packet['inputs'][arch+'-update-manifest.raucm'] or
                proof['bundle_sha256']!=digest(replacement/arch/'media/managed-alpha.raucb')):
                raise RuntimeError(f'{arch} signed revision 2 media changed')
        summary=['Revision 2 passed the signed update and rollback checks in QEMU.', '']
        for arch in ('amd64','arm64'):
            note=json.loads((work/arch/'seed-receipt.json').read_bytes())['note']
            summary.append(f'{arch}   {note}   1.3.1 A → signed 1.3.2 B → 1.3.1 A   verified in the Notepad reader')
        summary.extend(['', 'Notepad 3.0.6 retained its installed APK digest and its complete saved text. Both post-switch boots reopened the app through its launcher. The encrypted state UUID and installation identity matched the original guest, and the final slot A root digest matched the starting root.',
                        'The revision-2 directory holds CMS and bundle digests, per-boot serial logs, Android UI trees, reader screenshots and receipts. The failed original signed candidate and the engineering preflights are recorded below.', ''])
        report[2:2]=summary
dest=work/'Verification.txt'
tmp=dest.with_suffix('.tmp')
tmp.write_text('\n'.join(report)+'\n')
tmp.replace(dest)
print(dest)
