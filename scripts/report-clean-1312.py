"""Check fresh installation, update, and picker evidence and write the tester record."""
import configparser
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess

setup=runpy.run_path(str(Path(__file__).with_name('rehearse-clean-1312.py')))
repo=setup['scripts'].parent
report,bulk,package=(setup[k] for k in ('report','bulk','package'))
release=setup['previous']['pkg']
def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def require(ok,message):
    if not ok: raise ValueError(message)


def verify(arch,index):
    out=report/arch
    disk=bulk/arch
    def log(name,*markers):
        text=(out/name).read_text()
        for m in markers: require(m in text,f'{arch}/{name}: {m}')
        return text
    for label,size in [('workspace',16*1024**3),('installed',9332326400)]:
        info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',disk/(label+'.qcow2')]))
        require(info['virtual-size']==size and 'backing-filename' not in info,label)
    for label,parent in [('desktop-A','installed'),('stage','desktop-A'),('desktop-B','stage')]:
        path=disk/(label+'.qcow2')
        info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',path]))
        require(Path(info['full-backing-filename']).resolve()==(disk/(parent+'.qcow2')).resolve(),path)
        require(not (path.stat().st_mode & 0o222),path)
    log('prepare.log','No supported ext4 ZUNOWORK workspace','STEP_RC=0','reboot: Power down')
    installed=log('install.log','ZUNO_TRUST RESCUE_PIN_VERIFIED','M12_INSTALL_PHASE copy_verified',
                  'M12_INSTALL_PHASE encryption_and_recovery_created','M12_INSTALL_PHASE state_finalized',
                  f'M12_INSTALL_COMPLETE arch={arch}','PROVISION_RC=0','state_bytes=6979321856','FULL_EXPORT_MATCH','reboot: Power down')
    binding=re.search(r'BINDING_CREATED sha256=([0-9a-f]{64})',installed)[1]
    require(binding+'  installed.binding' in installed,'binding mismatch')
    proof=release['read'](release['updates']/'signed-bundle-verification.json')['architectures'][arch]
    manifest=release['updates']/arch/'update-manifest.raucm'
    require(sha(manifest)==proof['manifest_sha256'],'manifest digest')
    bundle=next(row for row in index['artifacts'] if row['path']==f'media/{arch}/managed-alpha-update.raucb')
    require(bundle['sha256']==proof['bundle_sha256'],'bundle digest')
    spec=configparser.ConfigParser(); spec.read(manifest)
    root=spec['image.rootfs']['sha256']
    log('stage/control.log','GRUB_ORIGINAL_RESTORED','managed-alpha-update.raucb: OK',
        f'ZUNO_TRUST VERIFIED manifest_sha256={proof["manifest_sha256"]} payload_verity=1',
        'INSTALL_WORKER_COMPLETE verified_exit=0','STAGE_COMPLETE inactive_ready=1 reboot_required=1',
        root+'  -','ORDER=B A','reboot: Power down')
    for slot,version in [('A','1.3.10'),('B','1.3.12')]:
        label='desktop-'+slot
        serial=log(label+'/boot.log',f'GRUB_SELECT slot={slot}',f'HEALTHY slot={slot} version={version}','GREETER_FRAME',
                   'LOGIN_ACTIVE','FADE_IN_COMPLETE',f'version={version} slot={slot}','reboot: Power down')
        require('debug-shell.service' not in serial and 'HEALTH_FAILED' not in serial,'ordinary healthy boot')
        log(label+'/system.txt',f'{version} | slot {slot}')
        require((out/label/'system.png').stat().st_size>0,'System details screenshot')
    markers=['ZUNO_UPDATE_UI FILES count=2','ZUNO_UPDATE_UI FILES count=2','ZUNO_UPDATE_UI SUBMITTED',
             'INSTALL_WORKER_BEGIN active=B bundle=test-invalid.raucb','TRUST_REFUSED inactive_slot_untouched=1','ZUNO_UPDATE_UI REFUSED']
    pos=0
    for m in markers: pos=serial.index(m,pos)+len(m)
    require(serial.count('INSTALL_WORKER_BEGIN')==1,'unexpected update worker')
    log('desktop-B/review.txt','managed-alpha-update.raucb')
    log('desktop-B/bad-review.txt','test-invalid.raucb')
    log('desktop-B/refusal.txt','Update refused or failed')
    unchanged=json.loads((out/'inactive-slot.json').read_bytes())
    require(unchanged['stage']==unchanged['desktop-B'] and unchanged['stage']['bytes']==2**30,'Inactive slot readback')
    return dict(inactive_A_sha256=unchanged['desktop-B']['partition_sha256'],architecture=arch,export_bytes_compared=9332326400,initial='1.3.10 A',updated='1.3.12 B',
                binding_sha256=binding,update_manifest_sha256=proof['manifest_sha256'],installed_root_sha256=root,
                picker_checks=['list','review signed bundle','cancel without staging','submit malformed bundle','display refusal'])


def main():
    index=release['read'](package/'release-index.json')
    require(sha(package/'release-index.json')=='f1ed89c11975dae36dced7fd7d365a40b297342bc915ffeb6a4daee07d86e6a7','index')
    require(sha(package/'release-index.cms')=='b271e20e65ebd22c11d1232dad56809d3d3b5467e698cc2a1f3839113a99fa34','CMS')
    require(release['read'](report/'host-verification.json')=={'candidate':release['candidate'],'verified_artifacts':9},'signed package')
    rows=[verify(arch,index) for arch in ('amd64','arm64')]
    (report/'Verified-results.json').write_text(json.dumps(dict(candidate=index['candidate'],physical_arm64='pending',runs=rows),indent=2)+'\n')
    text='''ZunoOS 1.3.12 Managed Alpha • Clean-install tester rehearsal
7 December 2026

PASS on x86-64 BIOS and ARM64 UEFI in QEMU. The host authenticated the release index against the enrolled bootstrap certificate and verified all nine indexed artifacts.

Clean installation
Each guest booted its packaged read-only rescue image and started with a new 16 GiB workspace and a blank 8900 MiB export disk, both without backing files. The installer verified its signed template pin, created encrypted state and recovery material, and bound the exported installation to its recovery header. The export matched the provisioned image across all 9,332,326,400 bytes. Each installed system booted 1.3.10 on A, accepted graphical login and displayed its version and slot in System details.

Signed update
The stock A desktop uses the operator-assisted path for this first update. On a child of the clean installation, the operator supplied the matching packaged bundle. The installed updater verified its signed manifest and verity payload, installed to B and selected B for the next boot. Disk readback matched the signed root hash for each architecture. In a subsequent ordinary boot, slot B passed the health check, accepted graphical login and displayed 1.3.12 in System details.

Desktop picker
In System details on B, the signed-in tester opened the picker, reviewed the genuine packaged update and cancelled. Cancellation started no worker. The tester then submitted a malformed bundle. Exactly one worker ran, refused it before an inactive-slot write, and the picker displayed the refusal. Independent readbacks of the complete 1 GiB inactive A partition matched before and after the picker test. Both guests shut down normally.

Physical ARM64 testing remains pending. Disposable QEMU disks are on Seagate. HD2 contains per-architecture serial logs and desktop screenshots. Verified-results.json records the manifest and installed-root digests.
'''
    (report/'Verified-results.txt').write_text(text)
    files=sorted(p for p in report.rglob('*') if p.is_file() and p.name!='Evidence-SHA256SUMS')
    (report/'Evidence-SHA256SUMS').write_text(''.join(sha(p)+'  '+str(p.relative_to(report))+'\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=report,check=True)
    print(f'{len(files)} evidence files checked')

if __name__=='__main__': main()
