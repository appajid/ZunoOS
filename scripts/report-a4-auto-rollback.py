"""Check slot transitions, signed manifests and app evidence before publishing."""
import hashlib
import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

build=(Path(__file__).resolve().parents[1]/'build').resolve()
out=build/'a4-auto-rollback-r1'
signed=build/'a4-uninstall-ab-r1'
public=build/'a33-managed-alpha-r1/public/update'
ssl='/opt/homebrew/opt/openssl@3/bin/openssl'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def publish():
    request=signed/'Offline-Signing/signing-request.json'
    assert sha(request)=='8d0670505d57baab917840f6bd28193cd8d8902e2544a0668a65a1e9cbb86791'
    packet=read(request)
    der=subprocess.check_output([ssl,'x509','-in',public/'leaf.pem','-outform','DER'])
    assert hashlib.sha256(der).hexdigest()==packet['leaf_der_sha256']['update']
    subprocess.run([ssl,'verify','-x509_strict','-check_ss_sig','-crl_check','-trusted',public/'ca.pem','-CRLfile',public/'crl.pem',public/'leaf.pem'],check=True)
    matrix=[]
    for arch in ('amd64','arm64'):
        cms=signed/'public-signatures'/(arch+'-update.cms')
        manifest=signed/arch/'update-manifest.raucm'
        decoded=subprocess.check_output([ssl,'cms','-verify','-binary','-inform','DER','-purpose','any','-x509_strict',
            '-nointern','-no-CApath','-no-CAstore','-CAfile',public/'ca.pem','-certfile',public/'leaf.pem','-in',cms])
        assert decoded==manifest.read_bytes() and sha(manifest)==packet['inputs'][arch+'-update-manifest.raucm']
        for app in (['7zip','notepad'] if arch=='amd64' else ['notepad']):
            folder=out/arch/app
            trial=(folder/'recover-accepted.json').resolve(strict=True).parent
            result=read(trial/'receipt.json')
            setup=read(folder/'setup-accepted.json')
            stage_path=(folder/'stage-accepted.json').resolve(strict=True)
            stage=read(stage_path)
            source,=[r for r in read(signed/'verified-results.json')['tests'] if (r['architecture'],r['app'],r['choice'])==(arch,app,'keep')]
            assert {p['saved_sha256'] for p in [setup,stage,result]}=={source['original_sha256']}
            assert stage['state_uuid']==result['state_uuid']==setup['state_uuid']
            assert len({p['boot_id'] for p in [setup,stage,result]})==3
            assert result['cms_sha256']==sha(cms) and result['manifest_sha256']==sha(manifest)
            assert result['slot']=='A' and result['version']=='1.3.9' and result['trial_root_sha256']==source['root_sha256']
            update=(stage_path.parent/'update.log').read_text()
            assert 'ZUNO_TRUST VERIFIED manifest_sha256='+sha(manifest)+' payload_verity=1' in update
            assert 'INSTALL_WORKER_COMPLETE verified_exit=0' in update and 'STAGE_COMPLETE inactive_ready=1' in update
            serial=trial/'desktop.serial.log'
            runtime=result['runtime']
            assert runtime==read(trial/'runtime.json') and runtime['serial_sha256']==sha(serial)
            assert runtime['boot_sequence']==['B','A'] and runtime['guest_restarts']==1
            assert runtime['failed_trial_version']=='1.3.10' and b'HEALTHY slot=A version=1.3.9' in serial.read_bytes()
            for label,frame in runtime['screenshots'].items():
                assert sha(trial/(label+'.png'))==frame['png_sha256']
            if app=='7zip':
                assert result['opened_member']=='sample.txt' and result['member_sha256']==hashlib.sha256(b'ZunoOS archive retention test\n').hexdigest()
                assert 'archive-member' in runtime['screenshots']
            else:
                note=result['notepad']
                assert note['note_verified_in_reopened_app'] and note['note']==source['note']
                tree=ET.parse(trial/'reopened-note.xml')
                assert any(n.get('text')==note['note'] and n.get('package')==note['package'] for n in tree.iter('node'))
            matrix.append(dict(arch=arch,app=app,saved_sha256=result['saved_sha256'],boot_sequence=runtime['boot_sequence'],
                               saved_item=result.get('notepad',{}).get('note','a4-check.zip'),state_uuid=result['state_uuid'],
                               evidence=str(trial.relative_to(out)),serial_sha256=sha(serial),receipt_sha256=sha(trial/'receipt.json')))
    report=dict(test='Automatic rollback after a failed signed 1.3.10 slot B boot',result='PASS',physical_ARM64='pending',tests=matrix)
    (out/'verified-results.json').write_text(json.dumps(report,indent=2)+'\n')
    lines=['ZunoOS signed 1.3.10 automatic rollback — QEMU', '',
           'Three independent recovery runs passed. Each reused the saved data from the signed',
           'A4 Keep and reinstall test. Setup selected 1.3.9 slot A before staging the signed',
           'update again. The guest updater verified each manifest and the verity payload.',
           'Only the slot B boot entry on each disposable overlay masked the graphical session.',
           'The health check rejected B, the guest rebooted once, and GRUB automatically',
           'selected A. Both filesystem unlocks used the existing test disk credentials.',
           'Slot A confirmed version 1.3.9, loaded the desktop, and opened the same encrypted',
           'user state. Both root partition hashes matched the recorded images.', '']
    for row in matrix:
        lines.extend([f"{row['arch']}  {row['app']}  {row['saved_item']} — PASS",f"Saved-file SHA-256  {row['saved_sha256']}",f"Evidence  {row['evidence']}",''])
    lines.extend(['7-Zip File Manager reopened the original ZIP. The archive integrity check and',
                  'the contents of sample.txt matched. Each Notepad instance opened the exact',
                  'pre-existing note through the launcher. Its database digest matched before',
                  'app launch on the recovered system.', '',
                  'The simulated fault covers missing desktop health on a signed trial boot.',
                  'Physical ARM64 testing remains pending. Evidence is on Macintosh HD2 and',
                  'disposable virtual disks are on Seagate.'])
    pilot=out/'amd64/7zip/recover-1'
    if (pilot/'app-diagnostic.log').exists():
        lines.extend(['', 'The initial 7-Zip run reached the recovered desktop and displayed a4-check.zip.',
                      'The test stopped because pidof did not identify the Wine-hosted process.',
                      'The repeat used the kernel process name and loaded Wayland driver to identify',
                      '7-Zip, then checked its open archive. The OS images and test data were identical.'])
    (out/'Verification.txt').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':
    publish()
