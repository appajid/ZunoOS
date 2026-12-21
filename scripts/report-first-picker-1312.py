"""Validate the recorded GUI flow and hash B against the signed manifest."""
import argparse
import configparser
import hashlib
import json
import runpy
import subprocess
from pathlib import Path

scripts=Path(__file__).resolve().parent
setup=runpy.run_path(str(scripts/'first-picker-installer-1312.py'))
report,bulk,release,sha,require=(setup[k] for k in ('report','bulk','release','sha','require'))
hash_root=runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']


def signed_install_evidence(arch, storage, install_log):
    kit = report/'Offline-Signing'
    request_file = kit/'signing-request.json'
    require(sha(request_file) == '96e2b22224d93416a1ffe3e9f7ec5c1eb90d516d56307325cb74ebfe01ae211b', 'Reviewed request')
    request = json.loads(request_file.read_bytes())
    enrollment = release['trust']/'enrollment.txt'
    role = enrollment.parent/'rescue'
    require(sha(enrollment) == request['enrollment_manifest_sha256'] == release['enrollment'], 'Enrollment')
    enrolled = enrollment.read_text().splitlines()
    for name in ('leaf.pem','ca.pem','crl.pem'):
        require(f'{sha(role/name)}  rescue/{name}' in enrolled, 'Enrolled rescue '+name)
    ssl = release['openssl']
    leaf = role/'leaf.pem'
    der = subprocess.check_output([ssl,'x509','-in',leaf,'-outform','DER'])
    leaf_hash = hashlib.sha256(der).hexdigest()
    require(leaf_hash == request['leaf_der_sha256']['rescue'], 'Rescue signer identity')
    trust = ['-no-CAstore','-no-CApath','-CAfile',role/'ca.pem']
    subprocess.run([ssl,'verify','-crl_check','-x509_strict',*trust,'-CRLfile',role/'crl.pem',leaf],check=True)
    signature = report/'public-signatures'/f'{arch}-rescue.cms'
    pin = kit/f'{arch}-rescue-template-pin.txt'
    pin_hash = sha(pin)
    require(pin_hash == request['inputs'][pin.name], 'Reviewed pin')
    verify = [ssl,'cms','-verify','-binary','-inform','DER','-in',signature,'-nointern',
              '-certfile',leaf,*trust,'-purpose','any','-content']
    require(subprocess.check_output(verify+[pin]) == pin.read_bytes(), 'Detached rescue CMS')
    other = 'amd64' if arch == 'arm64' else 'arm64'
    require(subprocess.run(verify+[kit/f'{other}-rescue-template-pin.txt'],capture_output=True).returncode != 0,
            'Signature accepted the other architecture')
    marker = f'RESCUE_PIN_VERIFIED arch={arch} sha256={pin_hash}'
    require(marker in install_log and marker in (report/arch/'seal.log').read_text(), 'Guest pin differs')
    for name,size in [('workspace',16*1024**3),('installed',8900*1024**2)]:
        info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',storage/arch/(name+'.qcow2')]))
        require(info['virtual-size']==size and 'backing-filename' not in info, 'Standalone installation disks')
    for child,parent in [('first-update','installed'),('first-update-B','first-update')]:
        info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',storage/arch/(child+'.qcow2')]))
        require(Path(info['full-backing-filename']).resolve() == (storage/arch/(parent+'.qcow2')).resolve(), 'Boot disk lineage')
    media = bulk/'signed-media/media'/arch/'managed-alpha-rescue.img'
    return dict(cms_sha256=sha(signature), signed_pin_sha256=pin_hash, rescue_leaf_der_sha256=leaf_hash,
                sealed_installer_sha256=sha(media), cross_architecture_pin_refused=True, export_bytes_compared=8900*1024**2)


def audit(arch,signed):
    directory=report/'signed-clean' if signed else report
    storage=bulk/'signed-clean' if signed else bulk
    label='first-update' if signed else 'qa-update'
    path=directory/arch
    manifest=release['updates']/arch/'update-manifest.raucm'
    proof=release['read'](release['updates']/'signed-bundle-verification.json')['architectures'][arch]
    require(sha(manifest)==proof['manifest_sha256'],'Wrong manifest')
    spec=configparser.ConfigParser()
    spec.read(manifest)
    image=spec['image.rootfs']
    require(spec['update']['version']=='1.3.12','Wrong signed version')
    logs=(path/label/'boot.log').read_text()
    ordered=['HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
        'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb',
        'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',
        'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY','reboot: Power down']
    pos=0
    for item in ordered: pos=logs.index(item,pos)+len(item)
    require(logs.count('INSTALL_WORKER_BEGIN')==1 and 'debug-shell.service' not in logs,'Unexpected worker or debug shell')
    for file,fragment in [('review','managed-alpha-update.raucb'),('ready','update verified')]:
        require(fragment in (path/label/(file+'.txt')).read_text().lower(),'Missing visible '+fragment)
    boot=(path/(label+'-B')/'boot.log').read_text()
    require(all(x in boot for x in ('GRUB_SELECT slot=B','HEALTHY slot=B version=1.3.12','LOGIN_ACTIVE','reboot: Power down'))
            and 'debug-shell.service' not in boot,'Slot B boot')
    require('1.3.12 | slot B' in (path/(label+'-B')/'system.txt').read_text(),'Slot B version display')
    if signed:
        install=(path/'install.log').read_text()
        for marker in ['RESCUE_PIN_VERIFIED','M12_INSTALL_COMPLETE arch='+arch,'FULL_EXPORT_MATCH']:
            require(marker in install,marker)
    disk=storage/arch/(label+'-B.qcow2')
    require(not disk.stat().st_mode & 0o222,'Disk is still writable')
    check=hash_root(disk,storage/arch,int(image['size']),'B')
    require(check['prefix_sha256']==image['sha256'],'Installed root mismatch')
    result=dict(architecture=arch,stage='signed-clean' if signed else 'pre-signing preflight',
                updated_from='1.3.10 A',updated_to='1.3.12 B',bundle_sha256=proof['bundle_sha256'],
                manifest_sha256=proof['manifest_sha256'],root_readback=check)
    if signed:
        result['rescue'] = signed_install_evidence(arch,storage,install)
    (path/'picker-results.json').write_text(json.dumps(result,indent=2)+'\n')


def summarize(signed):
    directory=report/'signed-clean' if signed else report
    heading='Signed blank-disk installation' if signed else 'Pre-signing desktop test'
    result=[json.loads((directory/a/'picker-results.json').read_bytes()) for a in ('amd64','arm64')]
    require(all(r['stage']==('signed-clean' if signed else 'pre-signing preflight') for r in result),'Mixed stages')
    text=(heading+' • ZunoOS 1.3.12 first desktop update\n\n'
          'PASS on both x86-64 BIOS and ARM64 UEFI in QEMU. From a graphical login on 1.3.10 slot A, the tester opened System details, selected the packaged update, reviewed its filename, and confirmed installation. The desktop verified the signature and payload and displayed “Update verified”. After a graphical shutdown and cold boot, both desktops showed 1.3.12 on slot B. The B root on disk matched the signed manifest independently on each architecture. The update used the read-only QEMU update folder.\n\n')
    text+=('Each revised installer verified its production rescue signature before provisioning a blank disk. Both detached signatures matched the reviewed pin and enrolled rescue leaf, and each was rejected against the other architecture’s pin. Each installation export matched all 9,332,326,400 bytes of its provisioned image. The per-architecture picker-results.json records the sealed installer, signature, update manifest, and installed root digests.\n' if signed else
           'The installer candidate includes the picker in slot A and retains the original fallback root in B. Each GUI preflight used a child of the prior verified clean installation with the candidate A root. The stock rescue signature was refused for each revised template. Blank-disk provisioning from these revised installers requires two new offline rescue signatures. The published 1.3.12 package still provisions the original baseline.\n')
    text+='\nPhysical ARM64 testing remains pending.\n'
    (directory/'Verified-results.txt').write_text(text)
    checks=directory/'Evidence-SHA256SUMS'
    evidence=[p for p in sorted(directory.rglob('*')) if p.is_file() and p!=checks and 'public-signatures' not in p.parts and 'signed-clean' not in p.relative_to(directory).parts]
    checks.write_text(''.join(sha(p)+'  '+p.relative_to(directory).as_posix()+'\n' for p in evidence))
    subprocess.run(['shasum','-a','256','--quiet','-c',checks.name],cwd=directory,check=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=('amd64','arm64','summarize'))
    p.add_argument('--signed-clean',action='store_true')
    args=p.parse_args()
    if args.action=='summarize': summarize(args.signed_clean)
    else: audit(args.action,args.signed_clean)
