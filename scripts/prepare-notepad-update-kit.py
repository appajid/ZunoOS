"""Pin the two QEMU-only manifests and the existing public Managed Alpha enrollment."""
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

repo=Path(__file__).resolve().parents[1]
work=(repo/'build/notepad-ab-persistence-r1').resolve()
releases=work.parents[1]/'releases'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--revision',type=int,choices=(1,2),default=1)
apps=parser.add_mutually_exclusive_group()
apps.add_argument('--mousepad',action='store_true')
apps.add_argument('--net',action='store_true')
apps.add_argument('--gnumeric',action='store_true')
apps.add_argument('--abiword',action='store_true')
apps.add_argument('--drawing',action='store_true')
apps.add_argument('--geany',action='store_true')
apps.add_argument('--xarchiver',action='store_true')
apps.add_argument('--a4-uninstall',action='store_true')
apps.add_argument('--android-installer',action='store_true')
apps.add_argument('--android-registration',action='store_true')
apps.add_argument('--full-personal',action='store_true')
apps.add_argument('--dpkg-backup',action='store_true')
apps.add_argument('--desktop-update',action='store_true')
apps.add_argument('--fresh-retention',action='store_true')
args=parser.parse_args()
version='1.3.3' if args.mousepad else '1.3.2'
if args.mousepad:
    if args.revision!=1: parser.error('Mousepad has its own candidate')
    work=work.parent/'mousepad-ab-r1'
if args.net:
    if args.revision!=1: parser.error('Net has its own candidate')
    work=work.parent/'net-ab-r1'
    version='1.3.4'
if args.gnumeric:
    if args.revision!=1: parser.error('Gnumeric has its own candidate')
    work=work.parent/'gnumeric-ab-r1'
    version='1.3.5'
if args.abiword:
    if args.revision!=1: parser.error('AbiWord has its own candidate')
    work=work.parent/'abiword-ab-r1'
    version='1.3.6'
if args.drawing:
    if args.revision!=1: parser.error('Drawing has its own candidate')
    work=work.parent/'drawing-ab-r1'
    version='1.3.7'
if args.geany:
    if args.revision!=1: parser.error('Geany has its own candidate')
    work=work.parent/'geany-ab-r1'
    version='1.3.8'
if args.xarchiver:
    if args.revision!=1: parser.error('Xarchiver has its own candidate')
    work=work.parent/'xarchiver-ab-r1'
    version='1.3.9'
if args.a4_uninstall:
    if args.revision!=1: parser.error('A4 guided uninstall has its own candidate')
    work=work.parent/'a4-uninstall-ab-r1'
    version='1.3.10'
if args.fresh_retention:
    if args.revision!=1: parser.error('Fresh retention uses its own candidate')
    work=work.parent/'fresh-retention-ab-r1'
    version='1.3.11'
if args.android_installer:
    if args.revision != 1: parser.error('The Android installer fix has its own candidate')
    work=work.parent/'android-installer-1316-r1'
    version='1.3.16'
if args.android_registration:
    if args.revision != 1: parser.error('The Android fix has its own candidate')
    work=work.parent/'android-registration-1315-r1'
    version='1.3.15'
if args.full_personal:
    if args.revision != 1: parser.error('The full-storage fix has its own candidate')
    work=work.parent/'full-personal-1314-r1'
    version='1.3.14'
if args.dpkg_backup:
    if args.revision != 1: parser.error('The dpkg backup fix has its own candidate')
    work=work.parent/'dpkg-backup-1313-r1'
    version='1.3.13'
if args.desktop_update:
    work=work.parent/'desktop-update-1312-r1'
    version='1.3.12'
if args.revision==2:
    work=work/'revision-2'
published=json.loads((releases/'Managed-Alpha-1.3.1-QEMU-RC2-R3-Offline-Signing/signing-request.json').read_bytes())
public=releases/'A3.3-alpha-production-enrollment-r1/public-enrollment/enrollment.txt'
def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
assert sha(public)==published['enrollment_manifest_sha256']
leaf=repo/'build/a33-managed-alpha-r1/public/update/leaf.pem'
der=subprocess.check_output(['/opt/homebrew/opt/openssl@3/bin/openssl','x509','-in',leaf,'-outform','DER'])
assert hashlib.sha256(der).hexdigest()==published['leaf_der_sha256']['update']
kit=work/'Offline-Signing'
if kit.exists(): raise FileExistsError(kit)
with tempfile.TemporaryDirectory(dir=work) as temp:
    stage=Path(temp)/'kit'
    stage.mkdir()
    shutil.copyfile(public,stage/'enrollment.txt')
    shutil.copyfile(repo/'scripts/sign-managed-alpha-offline.py',stage/'sign-managed-alpha-offline.py')
    request=dict(channel='managed-alpha',purpose='managed-alpha-qemu-notepad-update',
                 scope='1.3.2 Android Notepad persistence QEMU candidate, update only',
                 enrollment_manifest_sha256=sha(public),leaf_der_sha256={'update':published['leaf_der_sha256']['update']},inputs={})
    if args.mousepad:
        request.update(purpose='managed-alpha-qemu-mousepad-update',scope='1.3.3 native Mousepad persistence QEMU candidate, update only')
    if args.net:
        request.update(purpose='managed-alpha-qemu-net-update',scope='1.3.4 native Net persistence QEMU candidate, update only')
    if args.gnumeric:
        request.update(purpose='managed-alpha-qemu-gnumeric-update',scope='1.3.5 native Gnumeric workbook persistence QEMU candidate, update only')
    if args.abiword:
        request.update(purpose='managed-alpha-qemu-abiword-update',scope='1.3.6 native AbiWord document persistence QEMU candidate, update only')
    if args.drawing:
        request.update(purpose='managed-alpha-qemu-drawing-update',scope='1.3.7 native Drawing PNG persistence QEMU candidate, update only')
    if args.geany:
        request.update(purpose='managed-alpha-qemu-geany-update',scope='1.3.8 native Geany shell script persistence QEMU candidate, update only')
    if args.xarchiver:
        request.update(purpose='managed-alpha-qemu-xarchiver-update',scope='1.3.9 native Xarchiver ZIP persistence QEMU candidate, update only')
    if args.a4_uninstall:
        request.update(purpose='managed-alpha-qemu-a4-uninstall-update',
                       scope='1.3.10 guided uninstall for 7-Zip on amd64 and Android Notepad on amd64 and arm64, QEMU update only')
    if args.fresh_retention:
        request.update(purpose='managed-alpha-qemu-fresh-retention-update',
                       scope='1.3.11 version-only QEMU update for retained app data on fresh desktop-profile installations')
    if args.android_installer:
        request.update(purpose='managed-alpha-qemu-android-installer-update',
                       scope='1.3.16 Android installer fix on x86-64 and ARM64 QEMU, update manifests only')
    if args.android_registration:
        request.update(purpose='managed-alpha-qemu-android-registration-update',
                       scope='1.3.15 Android startup and installer registration on x86-64 and ARM64 QEMU, update manifests only')
    if args.full_personal:
        request.update(purpose='managed-alpha-qemu-full-personal-update',
                       scope='1.3.14 Files full-storage fix on x86-64 and ARM64 QEMU, update manifests only')
    if args.dpkg_backup:
        request.update(purpose='managed-alpha-qemu-dpkg-backup-update',
                       scope='1.3.13 encrypted-state dpkg database backups on x86-64 and ARM64 QEMU, update manifests only')
    if args.desktop_update:
        request.update(purpose='managed-alpha-qemu-desktop-picker-update',
                       scope='1.3.12 x86-64 and ARM64 QEMU desktop update picker, update manifests only')
    if args.revision==2:
        request['scope']+=('; revision 2, bounded update staging under the 64 MiB worker limit'
                           if args.desktop_update else '; revision 2, preserve root directory permissions')
        prior=work.parent/'Offline-Signing'
        if args.desktop_update and (work.parent/'Superseded-Offline-Signing-r1').is_dir():
            prior=work.parent/'Superseded-Offline-Signing-r1'
        request['supersedes_request_sha256']=sha(prior/'signing-request.json')
    for arch in ('amd64','arm64'):
        manifest=work/arch/'update-manifest.raucm'
        root=work/arch/'root.squashfs'
        spec=configparser.ConfigParser()
        spec.read(manifest)
        assert spec['update']['version']==version and spec['update']['compatible']==f'zunoos-managed-alpha-{arch}-update'
        assert spec['bundle']['format']=='verity' and int(spec['bundle']['verity-size'])>0
        assert sha(root)==spec['image.rootfs']['sha256'] and root.stat().st_size==int(spec['image.rootfs']['size'])
        if args.android_installer:
            audit=json.loads((work/arch/'bundle-audit/verified.json').read_bytes())
            if sha(manifest)!=audit['manifest_sha256'] or sha(work/arch/'construction.raucb')!=audit['bundle_sha256']:
                raise ValueError('Candidate differs from rescue audit')
        name=arch+'-update-manifest.raucm'
        shutil.copyfile(manifest,stage/name)
        request['inputs'][name]=sha(stage/name)
    packet=stage/'signing-request.json'
    packet.write_text(json.dumps(request,indent=2)+'\n')
    wrapper=stage/'sign-offline.sh'
    wrapper.write_text('''#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec /opt/homebrew/bin/python3 -I -B ./sign-managed-alpha-offline.py --packet "$PWD" \\
    --custody "/Volumes/ZunoOS Keys/ZunoOS-Alpha" --enrollment "$PWD/enrollment.txt" \\
    --output "$PWD/../public-signatures" --openssl /opt/homebrew/opt/openssl@3/bin/openssl \\
    --expected-request-sha256 '''+sha(packet)+'\n')
    sums=stage/'SHA256SUMS'
    sums.write_text(''.join(f'{sha(p)}  {p.name}\n' for p in sorted(stage.iterdir())))
    subprocess.run(['shasum','-a','256','-c',sums.name],cwd=stage,check=True)
    stage.rename(kit)
print('REQUEST',sha(kit/packet.name))
print('KIT_CHECKSUM_LIST',sha(kit/sums.name))
