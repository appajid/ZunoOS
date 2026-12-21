"""Freeze a QEMU-only Managed Alpha package from authenticated rescue and update media."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

scripts=Path(__file__).resolve().parent
old=runpy.run_path(str(scripts/'prepare-storage-release-1311.py'))
build, trust, enrollment, support, arches=(old[k] for k in ('build','trust','enrollment','support','arches'))
openssl='/opt/homebrew/opt/openssl@3/bin/openssl'
previous=old['package']
candidate='managed-alpha-1-3-12-qemu-r1'
evidence=build/'managed-alpha-1312-index-r1'
package=Path('/Volumes/Seagate/ZunoOS-managed-alpha-1.3.12-qemu-r1')
updates=build/'desktop-update-1312-r1/revision-2'
verify=runpy.run_path(str(scripts/'verify-managed-alpha-release.py'))
require=old['require']
read=old['read']
write=old['write_json']

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def media(arch):
    evidence.mkdir(exist_ok=True)
    old_index=previous/'release-index.json'
    require(sha(old_index)=='7470b9c33372e804ca5a858abf1fb0c79afec228d325bceefa9799d4049bddd7',old_index)
    verify['check_index_bytes'](openssl,old_index.read_bytes(),(previous/'release-index.cms').read_bytes(),trust,enrollment)
    names={r['path']:r for r in read(old_index)['artifacts']}
    rescue=f'media/{arch}/managed-alpha-rescue.img'
    bundle=f'media/{arch}/managed-alpha-update.raucb'
    proof=read(updates/'signed-bundle-verification.json')['architectures'][arch]
    manifest=updates/arch/'update-manifest.raucm'
    require(sha(manifest)==proof['manifest_sha256'],manifest)
    packet=updates/'Offline-Signing/signing-request.json'
    require(sha(packet)=='69735b140a6ddc69f02cc86846dc3b9e5874261befa3c246c0340ec0c0f4e495',packet)
    require(read(packet)['inputs'][arch+'-update-manifest.raucm']==sha(manifest),arch)
    folder=package/'media'/arch
    folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=folder) as scratch:
        w=Path(scratch)
        # Zero runs can be stored sparsely without changing the public raw image.
        subprocess.run(['qemu-img','convert','-f','raw','-O','raw','-S','4k',previous/rescue,w/'rescue'],check=True)
        require(sha(w/'rescue')==names[rescue]['sha256'] and (w/'rescue').stat().st_size==names[rescue]['bytes'],rescue)
        shutil.copyfile(updates/arch/'media/managed-alpha.raucb',w/'update')
        require(sha(w/'update')==proof['bundle_sha256'],bundle)
        with (w/'update').open('rb') as f:
            f.seek(-8,2)
            size=int.from_bytes(f.read(8),'big')
            require(0<size<=65536,size)
            f.seek(-8-size,2)
            cms=f.read(size)
        require(hashlib.sha256(cms).hexdigest()==proof['cms_sha256'],bundle)
        t=trust/'update'
        subprocess.run([openssl,'verify','-x509_strict','-crl_check','-trusted',t/'ca.pem','-CRLfile',t/'crl.pem',t/'leaf.pem'],check=True)
        decoded=subprocess.run([openssl,'cms','-verify','-binary','-inform','DER','-nointern','-no-CApath','-no-CAstore',
            '-purpose','any','-certfile',t/'leaf.pem','-CAfile',t/'ca.pem'],input=cms,capture_output=True,check=True).stdout
        require(decoded==manifest.read_bytes(),manifest)
        for src,dst in [('rescue',rescue),('update',bundle)]:
            (w/src).chmod(0o400)
            (w/src).rename(package/dst)
        g=support['Guest'](arch,package/rescue,evidence/(arch+'-rescue.log'),w,readonly=True,image_format='raw',prioritize_os_disk=True)
        try:
            support['prompt'](g)
            support['check'](g,'test "$(blockdev --getro /dev/vda)" = 1; /usr/bin/zuno-rescue-verify verify-rescue-pin; '
                +f'echo "{names["docs/Rescue-operator.txt"]["sha256"]}  /usr/share/zunoos/rescue-operator.txt" | sha256sum -c; echo PACKAGED_RESCUE_OK')
            g.shutdown('poweroff -f')
        finally: g.close()
    write(evidence/(arch+'-media.json'),dict(arch=arch,rescue_sha256=names[rescue]['sha256'],update=proof,
                                             rescue_log_sha256=sha(evidence/(arch+'-rescue.log'))))

def freeze():
    require(sha(trust/'enrollment.txt')==enrollment,trust)
    entries=(trust/'enrollment.txt').read_text().splitlines()
    for name in ('update/leaf.pem','update/ca.pem','update/crl.pem'):
        require(f'{sha(trust/name)}  {name}' in entries,name)
    for folder in ('signed-tests','automatic-rollback'):
        subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=updates/folder,check=True)
    for folder in ('docs','inventory','evidence'): (package/folder).mkdir()
    guide='docs/Rescue-operator.txt'
    shutil.copyfile(previous/guide,package/guide)
    old_rows={r['path']:r for r in read(previous/'release-index.json')['artifacts']}
    require(sha(package/guide)==old_rows[guide]['sha256'],guide)
    for name,folder in [('Signed-update-and-rollback.txt','signed-tests'),('Automatic-rollback.txt','automatic-rollback')]:
        shutil.copyfile(updates/folder/'Verified-results.txt',package/'evidence'/name)
    (package/'docs/Version-and-scope.txt').write_text('ZunoOS Managed Alpha 1.3.12 revision 2 for internal QEMU testing\n\n'
        'Choose amd64 for x86-64 BIOS or arm64 for ARM64 UEFI. The rescue image also serves as the installer. '
        'It provisions the 1.3.10 baseline. Apply the matching managed-alpha-update.raucb through the operator-assisted update path for a stock installation. '
        'After booting the signed update, System details on B displays 1.3.12 and offers the desktop update picker. '
        'The desktop available after rollback depends on the prior contents of A. The bundled rollback evidence used the picker-enabled engineering A image. '
        'Physical ARM64 testing is pending.\n')
    records={a:read(evidence/(a+'-media.json')) for a in arches}
    inventory=dict(installer_version='1.3.10',update_version='1.3.12',payload_revision=2,
                   previous_index_sha256=sha(previous/'release-index.json'),
                   update_signing_request_sha256=sha(updates/'Offline-Signing/signing-request.json'),
                   architectures=records)
    write(package/'inventory/source-inventory.json',inventory)
    rows=[]
    for p in sorted(package.rglob('*')):
        if p.is_dir(): continue
        require(p.is_file() and not p.is_symlink(),p)
        name=p.relative_to(package).as_posix()
        arch,kind=verify['MEDIA'].get(name,('all','support'))
        fingerprint=sha(p)
        if arch!='all':
            expected=records[arch]['rescue_sha256'] if kind=='rescue-image' else records[arch]['update']['bundle_sha256']
            require(fingerprint==expected,p)
        rows.append(dict(path=name,arch=arch,kind=kind,bytes=p.stat().st_size,sha256=fingerprint))
    require({r['path'] for r in rows}==set(verify['MEDIA'])|{guide,'docs/Version-and-scope.txt','inventory/source-inventory.json','evidence/Signed-update-and-rollback.txt','evidence/Automatic-rollback.txt'},'Unexpected package inventory')
    index=package/'release-index.json'
    write(index,dict(schema=1,candidate=candidate,channel='managed-alpha',version='1.3.12',track='qemu-alpha',
                     enrollment_sha256=enrollment,source_inventory_sha256=sha(package/'inventory/source-inventory.json'),artifacts=rows))
    checks={r['path']:r['sha256'] for r in rows}
    checks[index.name]=sha(index)
    (package/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(checks.items())))
    for p in package.rglob('*'):
        if p.is_file(): p.chmod(0o400)
    print(sha(index),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('phase',choices=(*arches,'freeze'))
    phase=parser.parse_args().phase
    if phase=='freeze': freeze()
    else: media(phase)
