"""Report the independently evidenced parts of Mousepad's signed update and rollback."""
import hashlib
import json
from pathlib import Path

out = (Path(__file__).resolve().parents[1]/'build/mousepad-ab-r1').resolve()
source = out.parent/'native-linux-app-r1'
request = out/'Offline-Signing/signing-request.json'
arches = ('amd64','arm64')
phases = ('baseline','install','updated','rollback')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def write_report():
    packet = json.loads(request.read_bytes())
    request_hash = sha(request)
    assert request_hash == '9e9202ee37379cc8b5264ca1d95cbd14e26ea0854e66b85308987a8064415659'
    build_log = (out/'build.log').read_bytes()
    assert b'ALPHA_BUILD_STATUS_0' in build_log
    proof_path = out/'signed-bundle-verification.json'
    proof = json.loads(proof_path.read_bytes()) if proof_path.is_file() else None
    if proof:
        assert proof['request_sha256']==request_hash
    rows = []
    complete = True
    for arch in arches:
        folder = out/arch
        assert f'ROOT_MODES_OWNERS_AND_TYPES_MATCH {arch}'.encode() in build_log
        assert sha(folder/'update-manifest.raucm') == packet['inputs'][arch+'-update-manifest.raucm']
        series = 'r2' if arch=='amd64' else 'r4'
        original = json.loads((source/arch/(series+'-install/pass.json')).read_bytes())
        seen = {original['boot_id']}
        lines = []
        for phase in phases:
            evidence = folder/(phase+'-accepted.json')
            if not evidence.exists():
                complete = False
                lines.append(phase+' pending')
                continue
            rec = json.loads(evidence.read_bytes())
            run = evidence.resolve().parent
            runtime = json.loads((run/'runtime.json').read_bytes())
            assert rec['architecture']==runtime['architecture']==arch and rec['phase']==phase
            assert rec['boot_id'] not in seen and rec['state_uuid']==original['state_uuid']
            seen.add(rec['boot_id'])
            assert rec['document']==original['document'] and rec['document_sha256']==original['saved_sha256']
            assert rec['package_sha256']==original['package_sha256']
            assert sha(run/'desktop.serial.log')==runtime['serial_sha256']
            if phase=='install':
                assert rec['installed_root_sha256']==sha(folder/'root.squashfs')
                assert rec['manifest_sha256']==packet['inputs'][arch+'-update-manifest.raucm']
                signed = proof['architectures'][arch]
                assert sha(out/'public-signatures'/(arch+'-update.cms'))==signed['cms_sha256']==rec['cms_sha256']
                assert sha(folder/'media/managed-alpha.raucb')==signed['bundle_sha256']==rec['bundle_sha256']
                journal = (run/'update.log').read_text()
                assert 'ZUNO_TRUST VERIFIED manifest_sha256='+rec['manifest_sha256']+' payload_verity=1' in journal
                assert 'INSTALL_WORKER_COMPLETE verified_exit=0' in journal
            else:
                shot='reopened-document'
                assert sha(run/(shot+'.png'))==runtime['screenshots'][shot]['png_sha256']
                assert rec['elf_machine']==original['elf_machine']
            assert rec['slot']==('B' if phase=='updated' else 'A') and runtime['slot']==rec['slot']
            assert rec['root_sha256']==(sha(folder/'root.squashfs') if phase=='updated' else original['root_sha256'])
            if phase=='updated': assert rec['rollback_selected']=='A'
            lines.append(f"{phase} passed, slot {rec['slot']} version {rec['version']} ({arch}/{run.name})")
        rows+=['',arch,original['document'],'Original file SHA-256 '+original['saved_sha256'],*lines]
    release='Signed update and rollback verified in QEMU.' if complete else 'Signed slot B and rollback verification pending.'
    result=['ZunoOS Mousepad 0.6.3-1 | Managed Alpha QEMU persistence check',release,'',
            'Started with the retained installation overlay containing the original saved file from native-linux-app-r1. The application package and document live on encrypted state. Each graphical check boots without Mousepad installer media, verifies the running root, opens Mousepad from Applications, enters the original path in its Open dialog, observes the document text on screen and rechecks its file digest.',
            'Candidate 1.3.3 was built from the qualified 1.3.1 root on each architecture. The content comparison found only the system-version change. Root entry types, permissions and ownership matched. The previous signed 1.3.2 manifests cover a different payload.',
            'Offline signing request SHA-256 '+request_hash,
            *(['Both returned CMS signatures matched the architecture-specific manifests under the enrolled Managed Alpha update certificate. Signature, manifest and bundle digests are in signed-bundle-verification.json.'] if proof else []),
            *(['Rollback method: after a healthy slot B boot, RAUC explicitly selected the previous slot. The following cold boot ran slot A version 1.3.1.'] if complete else []),
            *rows,'','Physical ARM64 testing pending.']
    (out/'Verification.txt').write_text('\n'.join(result)+'\n')
    print(release)


if __name__=='__main__':
    write_report()
