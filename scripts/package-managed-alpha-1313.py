"""Freeze the 1.3.13 candidate, exercise its packaged media, and prepare offline index signing."""
import argparse
import configparser
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

scripts = Path(__file__).resolve().parent
prior = runpy.run_path(str(scripts/'package-picker-installer-1312.py'))
r = prior['r']
build, trust, enrollment, sha, require, arches, read, write = (
    r[k] for k in ('build','trust','enrollment','sha','require','arches','read','write'))
previous = prior['package']
package = previous.with_name('ZunoOS-managed-alpha-1.3.13-qemu-r1')
candidate = 'managed-alpha-1-3-13-qemu-r1'
evidence = build/'managed-alpha-1313-index-r1'
updates = build/'dpkg-backup-1313-r1'
disks = package.parent/'ZunoOS-1313-r1-package-tests'
prior_digest = 'be1985ce2547689828b376afd13bb779e216df7b40904c6d9b1340a17e245cb4'
request_digest = '7846ff6f420aed7533bd51c4e14acf6dd234d8aaf2e1e3352e3f76a2289cd7d1'


def freeze(*, package=package, previous=previous, evidence=evidence, updates=updates, candidate=candidate,
           prior_digest=prior_digest, request_digest=request_digest, version='1.3.13',
           report_pins=None, published=None,
           change='1.3.13 includes the dpkg database backup fix. The evidence directory records retention of the five backup files, rollback after a failed trial boot and the successful desktop retry.'):
    require(not package.exists(), 'An existing release package must be preserved')
    prev_index = previous/'release-index.json'
    require(sha(prev_index) == prior_digest, 'Prior index identity')
    r['verify']['check_index_bytes'](r['openssl'],prev_index.read_bytes(),(previous/'release-index.cms').read_bytes(),trust,enrollment)
    previous_rows = {row['path']:row for row in read(prev_index)['artifacts']}
    old_inventory = previous/'inventory/source-inventory.json'
    require(sha(old_inventory)==previous_rows['inventory/source-inventory.json']['sha256'], 'Prior inventory')
    request = updates/'Offline-Signing/signing-request.json'
    bundles = read(updates/'signed-bundle-verification.json')
    require(sha(request)==request_digest==bundles['request_sha256'], version+' signing request')
    reports = {'signed-tests':'Signed-update-and-rollback','automatic-rollback':'Automatic-rollback',
               'recovered-picker-retry':'Recovered-picker-retry'}
    for folder in reports:
        if report_pins is not None:
            base=updates/folder
            sums='Evidence-SHA256SUMS'
            require(sha(base/sums)==report_pins[folder], 'Report identity '+folder)
        else:
            base = updates if folder=='signed-tests' else updates/folder
            sums = 'signed-tests/Evidence-SHA256SUMS' if folder=='signed-tests' else 'Evidence-SHA256SUMS'
        subprocess.run(['shasum','-a','256','--quiet','-c',sums],cwd=base,check=True)
    evidence.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=package.parent,prefix='.zuno-package-') as tmp:
        stage = Path(tmp)/'package'
        for name in ('docs','evidence','inventory'):
            (stage/name).mkdir(parents=True)
        guide = 'docs/Rescue-operator.txt'
        shutil.copyfile(previous/guide,stage/guide)
        require(sha(stage/guide)==previous_rows[guide]['sha256'],guide)
        for folder,name in reports.items():
            shutil.copyfile(updates/folder/'Verified-results.txt',stage/'evidence'/(name+'.txt'))
        (stage/'docs/Version-and-scope.txt').write_text(
            f'ZunoOS Managed Alpha {version} | Internal QEMU package revision 1\n\n'
            'Choose media/amd64 for x86-64 BIOS or media/arm64 for ARM64 UEFI. The rescue disk is also the installer. '
            'It is the signed picker-enabled installer from 1.3.12 revision 2 and provisions 1.3.10 on slot A. '
            'Follow Rescue-operator.txt and use --desktop-storage for the desktop profile.\n\n'
            'Attach the matching media directory as the read-only virtfs share zuno-updates. Log in, open System details (F12), '
            'choose an update file (U), select managed-alpha-update.raucb and confirm installation. After Update verified, '
            f'reboot into {version} on B. An existing installation on B updates the inactive A slot.\n\n'
            f'{change} Physical ARM64 testing remains pending.\n')
        if published is not None:
            shutil.copyfile(published/'SHA256SUMS',stage/'inventory/GitHub-SHA256SUMS')
            shutil.copyfile(published/f'ZunoOS-{version}-QEMU-Test-Guide.md',stage/'docs/QEMU-Test-Guide.md')
        records = {}
        for arch in arches:
            folder = stage/'media'/arch
            folder.mkdir(parents=True)
            rescue = f'media/{arch}/managed-alpha-rescue.img'
            # Sparse standalone copy preserves the exact logical sector contents.
            subprocess.run(['qemu-img','convert','-f','raw','-O','raw','-S','4k',previous/rescue,stage/rescue],check=True)
            proof = bundles['architectures'][arch]
            update = folder/'managed-alpha-update.raucb'
            shutil.copyfile(updates/arch/'media/managed-alpha.raucb',update)
            manifest = updates/arch/'update-manifest.raucm'
            require(sha(manifest)==read(request)['inputs'][arch+'-update-manifest.raucm']==proof['manifest_sha256'],arch)
            cfg = configparser.ConfigParser()
            cfg.read(manifest)
            require(cfg['update']['version']==version and cfg['update']['compatible']==f'zunoos-managed-alpha-{arch}-update', 'Update version')
            root = cfg['image.rootfs']
            with update.open('rb') as f:
                f.seek(-8,2)
                size = int.from_bytes(f.read(8),'big')
                require(0<size<=65536,'CMS trailer length')
                f.seek(-8-size,2)
                cms = f.read(size)
            require(r['verify']['digest'](cms)==proof['cms_sha256'] and cms==(updates/'public-signatures'/(arch+'-update.cms')).read_bytes(), 'Owner CMS trailer')
            enrolled = (trust/'enrollment.txt').read_text().splitlines()
            for name in ('ca.pem','leaf.pem','crl.pem'):
                require(f"{sha(trust/'update'/name)}  update/{name}" in enrolled,'Enrolled update authority')
            t = trust/'update'
            subprocess.run([r['openssl'],'verify','-x509_strict','-crl_check','-trusted',t/'ca.pem','-CRLfile',t/'crl.pem',t/'leaf.pem'],check=True)
            verified = subprocess.run([r['openssl'],'cms','-verify','-binary','-inform','DER','-nointern',
                '-no-CApath','-no-CAstore','-purpose','any','-certfile',t/'leaf.pem','-CAfile',t/'ca.pem'],
                input=cms,check=True,capture_output=True)
            require(verified.stdout==manifest.read_bytes(),'Authenticated update manifest')
            records[arch] = dict(rescue=read(old_inventory)['architectures'][arch]['rescue'],
                                 update=proof,root_sha256=root['sha256'],root_bytes=int(root['size']))
            print(arch,'media assembled and update CMS verified',flush=True)
        write(stage/'inventory/source-inventory.json',dict(installer_version='1.3.10',update_version=version,
              prior_index_sha256=prior_digest,update_signing_request_sha256=request_digest,architectures=records))
        rows = []
        for path in sorted(stage.rglob('*')):
            if path.is_dir(): continue
            name = path.relative_to(stage).as_posix()
            arch,kind = r['verify']['MEDIA'].get(name,('all','support'))
            digest = sha(path)
            if kind=='rescue-image': require(digest==previous_rows[name]['sha256']==records[arch]['rescue']['sealed_installer_sha256'],name)
            if kind=='rauc-verity-update': require(digest==records[arch]['update']['bundle_sha256'],name)
            rows.append(dict(path=name,arch=arch,kind=kind,bytes=path.stat().st_size,sha256=digest))
        index = stage/'release-index.json'
        write(index,dict(schema=1,candidate=candidate,channel='managed-alpha',version=version,track='qemu-alpha',
              enrollment_sha256=enrollment,source_inventory_sha256=sha(stage/'inventory/source-inventory.json'),artifacts=rows))
        hashes = {row['path']:row['sha256'] for row in rows}
        hashes[index.name] = sha(index)
        (stage/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(hashes.items())))
        for path in stage.rglob('*'):
            if path.is_file(): path.chmod(0o400)
        stage.rename(package)
    print('Frozen index',sha(package/'release-index.json'),flush=True)


def qualify(arch, *, package=package, evidence=evidence, disks=disks, version='1.3.13'):
    prior['boot_installer'](arch,media_package=package,report_dir=evidence)
    print(arch,'packaged installer and signed template verified',flush=True)
    folder = disks/arch
    folder.mkdir(parents=True)
    (evidence/'desktop'/arch).mkdir(parents=True)
    parent = prior['picker']['bulk']/'signed-clean'/arch/'installed.qcow2'
    require(parent.is_file() and not parent.stat().st_mode & 0o222,'Frozen clean-installed desktop')
    (folder/'clean-A.qcow2').symlink_to(parent)
    record = read(package/'inventory/source-inventory.json')['architectures'][arch]
    prior['picker']['desktop'](arch,'clean-A','update',location=(disks,evidence/'desktop'),media_package=package,
                             update_manifest=record['update']['manifest_sha256'],updated_version=version)
    result = runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root'](
        folder/'update-B.qcow2',folder,record['root_bytes'],'B')
    require(result['prefix_sha256']==record['root_sha256'],'Signed root readback on B')
    write(evidence/'desktop'/arch/'root-readback.json',result)
    print(arch,'desktop update and root readback verified',flush=True)


def preflight(*, package=package, evidence=evidence, target='1313-r1'):
    subprocess.run([sys.executable,scripts/'run-managed-alpha-rc1-index-qemu.py','--candidate',target,'--phase','preflight',
        '--package',package,'--build',build,'--enrollment',trust,'--evidence',evidence/'preflight',
        '--expected-index-sha256',sha(package/'release-index.json'),'--expected-enrollment-sha256',enrollment],check=True)


def finalize(*, package=package, evidence=evidence, version='1.3.13', target='1313-r1', date='9 December 2026', qualification_note=''):
    for arch in arches:
        record = read(package/'inventory/source-inventory.json')['architectures'][arch]
        require(read(evidence/'desktop'/arch/'root-readback.json')['prefix_sha256']==record['root_sha256'],arch)
        require('PACKAGED_INSTALLER_VERIFIED' in (evidence/(arch+'-installer.log')).read_text(),arch)
        require(f'{version} | slot B' in (evidence/'desktop'/arch/'update-B/system.txt').read_text(),arch)
    digest, kit_sum = runpy.run_path(str(scripts/'prepare-1311-index-kit.py'))['publish'](target)
    rows = read(package/'release-index.json')['artifacts']
    (evidence/'Pre-signing-results.txt').write_text(
        f'ZunoOS Managed Alpha {version} | QEMU package revision 1 | {date}\n\n'
        'x86-64 BIOS and ARM64 UEFI — PASS. Both packaged rescue images booted read-only. Each guest verified its signed template pin, '
        'the embedded installation template and the operator guide. Each desktop test started on a disposable child of a clean 1.3.10 A '
        f'installation made by this installer. The desktop picker authenticated and installed the packaged {version} update. After a cold boot, '
        f'B passed health checks and graphical login, displayed {version}, and its root payload matched the signed manifest.\n\n'
        f'Independent network-disabled QEMU guests verified the enrolled bootstrap trust, the index digest, their target media and all shared '
        f'artifacts, covering all {len(rows)} indexed files ({sum(row["bytes"] for row in rows):,} logical bytes). '
        'The prior CMS verified its original index and was refused on this index. The offline signer refused an incorrect expected hash.\n\n'
        f'{qualification_note}'
        f'Index SHA-256  {digest}\nKit checksum inventory SHA-256  {kit_sum}\nPackage  {package}\nOffline kit  {evidence/"Offline-Signing"}\n'
        'Offline signing, verification of the returned index CMS, and physical ARM64 testing remain pending.\n')
    sums = evidence/'Evidence-SHA256SUMS'
    paths = sorted(p for p in evidence.rglob('*') if p.is_file() and p!=sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in paths))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=evidence,check=True)
    print(digest,kit_sum,len(paths),'evidence files verified')


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=(*arches,'freeze','preflight','finalize'))
    phase=p.parse_args().phase
    if phase in arches: qualify(phase)
    else: {'freeze':freeze,'preflight':preflight,'finalize':finalize}[phase]()
