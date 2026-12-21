"""Freeze and preflight the picker-enabled revision of the 1.3.12 release package."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

scripts = Path(__file__).resolve().parent
picker = runpy.run_path(str(scripts/'first-picker-installer-1312.py'))
r = picker['release']
build, trust, enrollment, sha, require, arches = (r[k] for k in ('build','trust','enrollment','sha','require','arches'))
previous = r['package']
package = previous.with_name('ZunoOS-managed-alpha-1.3.12-qemu-r2')
evidence = build/'managed-alpha-1312-index-r2'
qualification = picker['report']/'signed-clean'
candidate = 'managed-alpha-1-3-12-qemu-r2'
prior_digest = 'f1ed89c11975dae36dced7fd7d365a40b297342bc915ffeb6a4daee07d86e6a7'
request_digest = '96e2b22224d93416a1ffe3e9f7ec5c1eb90d516d56307325cb74ebfe01ae211b'


def freeze():
    require(not package.exists(), 'Package already exists')
    prior = previous/'release-index.json'
    require(sha(prior)==prior_digest, 'Prior index')
    r['verify']['check_index_bytes'](r['openssl'],prior.read_bytes(),(previous/'release-index.cms').read_bytes(),trust,enrollment)
    old = {row['path']:row['sha256'] for row in json.loads(prior.read_bytes())['artifacts']}
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=qualification,check=True)
    kit = picker['report']/'Offline-Signing'
    require(sha(kit/'signing-request.json')==request_digest, 'Rescue signing request')
    pins = json.loads((kit/'signing-request.json').read_bytes())['inputs']
    evidence.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=package.parent,prefix='.zuno-package-1312-r2-') as tmp:
        stage = Path(tmp)/'package'
        for sub in ('docs','inventory','evidence'):
            (stage/sub).mkdir(parents=True)
        def copy(name, source, expected):
            dest = stage/name
            shutil.copyfile(source,dest)
            require(sha(dest)==expected,name)
        for name in ('docs/Rescue-operator.txt','evidence/Automatic-rollback.txt','evidence/Signed-update-and-rollback.txt'):
            copy(name,previous/name,old[name])
        shutil.copyfile(qualification/'Verified-results.txt',stage/'evidence/First-desktop-update.txt')
        (stage/'docs/Version-and-scope.txt').write_text(
            'ZunoOS Managed Alpha 1.3.12 • QEMU package revision 2\n\n'
            'Use media/amd64 for x86-64 BIOS or media/arm64 for ARM64 UEFI. The rescue image also installs the system. '
            'Use the included rescue operator procedure with --desktop-storage for the qualified desktop installation. '
            'The installer verifies its signed template and provisions 1.3.10 with the update picker on slot A.\n\n'
            'When starting the installed QEMU desktop, attach its architecture-specific media directory as the read-only '
            'virtfs share zuno-updates. Sign in, open System details (F12), choose an update file (U), select '
            'managed-alpha-update.raucb, and confirm Install signed update. After Update verified, restart or shut down '
            'and cold boot. System details should show 1.3.12 | slot B.\n\n'
            'The signed update bundles are identical to revision 1. The first-desktop-update evidence covers the revised '
            'installer. The other update and rollback records describe earlier tests of the same payloads. '
            'Internal QEMU qualification only. Physical ARM64 testing remains pending.\n')
        records = {}
        for arch in arches:
            result = json.loads((qualification/arch/'picker-results.json').read_bytes())
            rescue = result['rescue']
            require(result['architecture']==arch and result['stage']=='signed-clean'
                    and result['updated_from']=='1.3.10 A' and result['updated_to']=='1.3.12 B',arch)
            require(rescue['signed_pin_sha256']==pins[arch+'-rescue-template-pin.txt'],arch+' rescue pin')
            prefix = f'media/{arch}/'
            (stage/prefix).mkdir(parents=True)
            name = prefix+'managed-alpha-rescue.img'
            copy(name,picker['bulk']/'signed-media'/name,rescue['sealed_installer_sha256'])
            name = prefix+'managed-alpha-update.raucb'
            require(result['bundle_sha256']==old[name],arch+' signed update')
            copy(name,previous/name,old[name])
            records[arch] = result
        r['write'](stage/'inventory/source-inventory.json',dict(previous_index_sha256=prior_digest,
            rescue_signing_request_sha256=request_digest,architectures=records))
        rows = []
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                name = path.relative_to(stage).as_posix()
                arch,kind = r['verify']['MEDIA'].get(name,('all','support'))
                rows.append(dict(path=name,arch=arch,kind=kind,bytes=path.stat().st_size,sha256=sha(path)))
        index = stage/'release-index.json'
        r['write'](index,dict(schema=1,candidate=candidate,channel='managed-alpha',version='1.3.12',track='qemu-alpha',
            enrollment_sha256=enrollment,source_inventory_sha256=sha(stage/'inventory/source-inventory.json'),artifacts=rows))
        sums = {row['path']:row['sha256'] for row in rows}
        sums[index.name] = sha(index)
        (stage/'SHA256SUMS').write_text(''.join(f'{sums[name]}  {name}\n' for name in sorted(sums)))
        for path in stage.rglob('*'):
            if path.is_file(): path.chmod(0o400)
        stage.rename(package)
    print('Frozen index',sha(package/'release-index.json'),flush=True)


def boot_installer(arch, *, media_package=package, report_dir=evidence):
    image = media_package/'media'/arch/'managed-alpha-rescue.img'
    guide = sha(media_package/'docs/Rescue-operator.txt')
    pin = json.loads((qualification/arch/'picker-results.json').read_bytes())['rescue']['signed_pin_sha256']
    log = report_dir/f'{arch}-installer.log'
    with tempfile.TemporaryDirectory() as tmp:
        vm = r['support']
        guest = vm['Guest'](arch,image,log,Path(tmp),readonly=True,prioritize_os_disk=True)
        try:
            vm['prompt'](guest)
            vm['check'](guest,'test "$(blockdev --getro /dev/vda)" = 1; '
                'zuno-rescue-verify verify-rescue-pin; read target digest </etc/zunoos/install-source.pin; '
                f'test "$target" = {arch}; echo "$digest  /payload/install-template.img" | sha256sum -c; '
                f'echo "{guide}  /usr/share/zunoos/rescue-operator.txt" | sha256sum -c; echo PACKAGED_INSTALLER_VERIFIED',600)
            guest.shutdown('poweroff -f')
        finally: guest.close()
    require(f'RESCUE_PIN_VERIFIED arch={arch} sha256={pin}' in log.read_text(),arch)


def preflight():
    subprocess.run([sys.executable,scripts/'run-managed-alpha-rc1-index-qemu.py','--candidate','1312-r2',
        '--phase','preflight','--package',package,'--build',build,'--enrollment',trust,'--evidence',evidence/'preflight',
        '--expected-index-sha256',sha(package/'release-index.json'),'--expected-enrollment-sha256',enrollment],check=True)


def desktop_update(arch):
    disks = package.parent/'ZunoOS-1312-r2-package-tests'
    logs = evidence/'desktop'
    (disks/arch).mkdir(parents=True)
    (logs/arch).mkdir(parents=True)
    parent = picker['bulk']/'signed-clean'/arch/'installed.qcow2'
    require(not parent.stat().st_mode & 0o222, 'Expected a frozen clean installation')
    (disks/arch/'clean-A.qcow2').symlink_to(parent)
    picker['desktop'](arch,'clean-A','update',location=(disks,logs),media_package=package)


def finalize():
    for arch in arches:
        log = (evidence/f'{arch}-installer.log').read_text()
        require(all(marker in log for marker in ('PACKAGED_INSTALLER_VERIFIED','/payload/install-template.img: OK','STEP_RC=0','reboot: Power down')),arch)
        desktop = evidence/'desktop'/arch
        manifest = json.loads((qualification/arch/'picker-results.json').read_bytes())['manifest_sha256']
        log = (desktop/'update/boot.log').read_text()
        require(all(m in log for m in ('HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','ZUNO_UPDATE_UI SUBMITTED',
                'ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1',
                'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY','reboot: Power down')),arch)
        require('1.3.12 | slot B' in (desktop/'update-B/system.txt').read_text(),arch)
        require('HEALTHY slot=B version=1.3.12' in (desktop/'update-B/boot.log').read_text(),arch)
    fingerprint,kit_sum = runpy.run_path(str(scripts/'prepare-1311-index-kit.py'))['publish']('1312-r2')
    rows=json.loads((package/'release-index.json').read_bytes())['artifacts']
    text=f"""ZunoOS Managed Alpha 1.3.12 • QEMU package revision 2
Pre-signing results

PASS on x86-64 BIOS and ARM64 UEFI. Both standalone packaged installer images booted read-only in QEMU. Each guest authenticated its revised template with its production rescue pin and checked the full embedded template and the operator guide against their digests.

Independent offline QEMU guests verified the reviewed release index digest, the enrolled bootstrap certificate and revocation list, their own packaged installer and update bundle, and every shared artifact. Together they covered all {len(rows)} indexed files ({sum(row['bytes'] for row in rows):,} logical bytes). The earlier index CMS verified the earlier index and was refused on this revision. The offline kit refused a wrong expected digest.

The media digests match the prior blank-disk rehearsal, which also checked the installed B root against the signed manifest. In a fresh run from a disposable copy of each clean A installation, a tester logged in to 1.3.10, selected this package’s update in the desktop picker, and confirmed installation. Each guest verified the signed manifest and verity payload, displayed “Update verified”, and reached the 1.3.12 slot B desktop after a cold boot.

Release index SHA-256  {fingerprint}
Kit SHA256SUMS SHA-256 {kit_sum}
Package                {package}
Offline kit            {evidence/'Offline-Signing'}
Return public CMS      {evidence/'release-index.cms'}

Offline signing and verification of the returned release-index CMS remain pending. Physical ARM64 testing remains pending.
"""
    (evidence/'Pre-signing-results.txt').write_text(text)
    files=sorted(p for p in evidence.rglob('*') if p.is_file() and p.name!='Evidence-SHA256SUMS')
    (evidence/'Evidence-SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=evidence,check=True)
    print(text)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('freeze',*arches,'preflight','finalize','desktop'))
    parser.add_argument('--arch',choices=arches)
    args=parser.parse_args()
    phase=args.phase
    if phase in arches: boot_installer(phase)
    elif phase=='desktop':
        if not args.arch: parser.error('Desktop verification requires --arch')
        desktop_update(args.arch)
    else: {'freeze':freeze,'preflight':preflight,'finalize':finalize}[phase]()
