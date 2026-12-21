"""Rehearse a fresh install followed by the first desktop update from signed Managed Alpha media."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import shutil

scripts = Path(__file__).resolve().parent
release = runpy.run_path(str(scripts / 'package-managed-alpha-1313.py'))
picker = release['prior']['picker']
package = release['package']
evidence = release['evidence'] / 'clean-install'
disks = package.parent / 'ZunoOS-1313-r1-clean-rehearsal'
sha, read, require = (release[key] for key in ('sha','read','require'))
index_pin = 'a2a8e29f471484f71003d231cb6ab2cbf87359093597e24dc5da2b7b65dfcc0a'
cms_pin = '3543f9450834504799bf908412a189620f3c3d984b6869537a474e571ddd8bc4'


version = '1.3.13'
report_date = '9 December 2026'
artifact_count = 10


def authenticate():
    require(sha(package/'release-index.json') == index_pin and sha(package/'release-index.cms') == cms_pin,
            'Reviewed package identity')
    result = release['r']['verify']['verify'](package, release['trust'], release['enrollment'], release['r']['openssl'])
    require(result == dict(candidate=release['candidate'],verified_artifacts=artifact_count), 'Package coverage')
    evidence.mkdir()
    release['write'](evidence/'package-verification.json',dict(**result,index_sha256=index_pin,cms_sha256=cms_pin))
    disks.mkdir()
    print(f'Verified release index CMS and {artifact_count} indexed artifacts', flush=True)


def exercise(arch):
    receipt = read(evidence/'package-verification.json')
    require(receipt['index_sha256'] == sha(package/'release-index.json') == index_pin and
            receipt['cms_sha256'] == sha(package/'release-index.cms') == cms_pin, 'Package identity')
    record = read(package/'inventory/source-inventory.json')['architectures'][arch]
    picker['clean']['install'](arch,bulk=disks,report=evidence,package=package)
    print(arch,'provisioned and verified the complete exported disk',flush=True)
    picker['desktop'](arch,'installed','first-update',location=(disks,evidence),media_package=package,
                      update_manifest=record['update']['manifest_sha256'],updated_version=version)
    audit(arch,record)


def audit(arch,record):
    folder, out = disks/arch, evidence/arch
    for name,size in [('workspace',16*1024**3),('installed',8900*1024**2)]:
        info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',folder/(name+'.qcow2')]))
        require('backing-filename' not in info and info['virtual-size']==size, 'Standalone blank disk lineage')
    for name,parent in [('first-update','installed'),('first-update-B','first-update')]:
        info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',folder/(name+'.qcow2')]))
        require(Path(info['full-backing-filename']).resolve()==(folder/(parent+'.qcow2')).resolve(), 'Updated disk lineage')
    install = (out/'install.log').read_text()
    for marker in ('RESCUE_PIN_VERIFIED arch='+arch+' sha256='+record['rescue']['signed_pin_sha256'],
                   'M12_INSTALL_COMPLETE arch='+arch,'PROVISION_RC=0','FULL_EXPORT_MATCH','reboot: Power down'):
        require(marker in install,marker)
    manifest = record['update']['manifest_sha256']
    before = (out/'first-update/boot.log').read_text()
    after = (out/'first-update-B/boot.log').read_text()
    for trace,slot,markers in [
        (before,'A',['HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
                     'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb',
                     'ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1','INSTALL_WORKER_COMPLETE verified_exit=0',
                     'ZUNO_UPDATE_UI READY','reboot: Power down']),
        (after,'B',['CONFIRM_MARKED slot=B',f'HEALTHY slot=B version={version}','LOGIN_ACTIVE','reboot: Power down'])]:
        require(re.findall(r'GRUB_SELECT slot=([AB])',trace)==[slot] and 'HEALTH_FAILED' not in trace,'Boot sequence')
        offset=0
        for marker in markers:
            offset=trace.index(marker,offset)+len(marker)
    require(before.count('INSTALL_WORKER_BEGIN')==1 and f'{version} | slot B' in (out/'first-update-B/system.txt').read_text(),
            'First picker update and visible system identity')
    actual = runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root'](
        folder/'first-update-B.qcow2',folder,record['root_bytes'],'B')
    require(actual['prefix_sha256']==record['root_sha256'], 'Installed B payload differs from signed inventory')
    release['write'](out/'result.json',dict(arch=arch,baseline='1.3.10 A',after_reboot=version+' B',export_bytes=9332326400,
                    update_manifest_sha256=manifest,signed_payload_sha256=record['root_sha256'],root_readback=actual))
    print(arch,'first desktop update, confirmed B boot and payload readback passed',flush=True)


def check_1316_readback(arch, result):
    out=evidence/arch
    prepare=(out/'prepare.log').read_text()
    require('ZUNO_RESCUE_READY arch='+arch in prepare and prepare.count('STEP_RC=0')==2
            and 'reboot: Power down' in prepare, 'Blank workspace preparation')
    install=(out/'install.log').read_text()
    binding=re.search(r'BINDING_CREATED sha256=([a-f0-9]{64})',install)
    require(binding and binding.group(1)+'  installed.binding' in install and 'STEP_RC=2' not in install,
            'Recovery binding readback')
    reference=read(evidence.parent/'desktop'/arch/'root-readback.json')
    require(result['root_readback']==reference, 'Full slot B differs from the qualified partition')
    for phase in ('first-update','first-update-B'):
        boot=(out/phase/'boot.log').read_text()
        for error in ('Kernel panic','Oops:', 'EXT4-fs error', 'SQUASHFS error', 'Buffer I/O error',
                      'fsck exited with status code 8', 'oom-kill', 'worker query timed out',
                      'ZUNO_UPDATE_UI REFUSED', 'HEALTH_FAILED'):
            require(error not in boot, f'{arch} {phase} {error}')
        require(boot.count('INSTALL_WORKER_BEGIN')==int(phase=='first-update'), 'Repeated installation')
    checks={}
    for name in ('workspace','installed','first-update','first-update-B'):
        image=disks/arch/(name+'.qcow2')
        require(not image.is_symlink() and not image.stat().st_mode & 0o222, 'Expected a frozen disk')
        check=json.loads(subprocess.check_output(['qemu-img','check','-f','qcow2','--output=json',image]))
        require(all(check.get(k,0)==0 for k in ('check-errors','corruptions','leaks')),name)
        checks[name]=check
    release['write'](out/'disk-checks.json',checks)


def summarize():
    lines = [f'ZunoOS Managed Alpha {version} | Clean-install rehearsal | {report_date}','']
    for arch in release['arches']:
        result=read(evidence/arch/'result.json')
        require(result['after_reboot']==version+' B' and result['root_readback']['prefix_sha256']==result['signed_payload_sha256'],arch)
        outcome='passed on retry' if (evidence/(arch+'-attempt-1')).exists() else 'passed'
        lines.extend([f'{arch} QEMU {outcome}. New disk → 1.3.10 A → first desktop picker update → confirmed {version} B.',
                      'Verified B payload SHA-256  '+result['signed_payload_sha256'],''])
    lines.extend([f'The host authenticated the release-index CMS against enrolled public trust and verified all {artifact_count} indexed files.',
                  'Each read-only installer authenticated its template, provisioned a new desktop installation and exported it to a new standalone virtual disk. The full 9,332,326,400-byte export matched the provisioned disk image.',
                  f'After graphical login on A, the tester selected the packaged bundle in the desktop picker. Each guest verified the signed manifest and verity payload. The picker displayed “Update verified”. After desktop shutdown and a cold boot, GRUB selected B directly. The system confirmed B as healthy and reached graphical login. System details displayed “{version} | slot B”. An independent readback matched the installed B payload to the signed package inventory.',
                  *[f'{arch} initramfs reported fsck exit 8 on the read-only installer medium. Provisioning and installed-system checks passed.'
                    for arch in release['arches'] if 'fsck exited with status code 8' in (evidence/arch/'install.log').read_text()],
                  '', 'Index SHA-256  '+index_pin,'Public CMS SHA-256  '+cms_pin,'Disposable disks  '+str(disks),
                  'Physical ARM64 testing remains pending.'])
    if version=='1.3.16':
        for arch in release['arches']:
            result=read(evidence/arch/'result.json')
            check_1316_readback(arch,result)
            lines.append(arch+' full slot B SHA-256  '+result['root_readback']['partition_sha256'])
        attempt=evidence/'arm64-attempt-1'
        if attempt.exists():
            failed=(attempt/'install.log').read_text()
            probe=(attempt/'binding-recheck.log').read_text()
            bindings=re.findall(r'BINDING_CREATED sha256=([a-f0-9]{64})',probe)
            require('PROVISION_RC=0' in failed and 'cryptsetup refused' in failed and 'FULL_EXPORT_MATCH' not in failed,
                    'Check the interrupted ARM64 run')
            require('RECHECK_MATCH' in probe and len(bindings)==3 and len(set(bindings))==1,'Binding recheck')
            lines.extend(['', 'ARM64 passed on a fresh retry. The first attempt provisioned the image but stopped '
                          'before export when zuno-rescue bind reported cryptsetup refused. The cause remains unknown. '
                          'On a disposable overlay of that workspace, the signed rescue tool subsequently produced '
                          'three byte-identical bindings. No recovery checks were skipped. The retry started with new '
                          'blank disks and unchanged signed media. The initial failure remains open for investigation.', ''])
        lines.extend(['Both complete slot B partitions matched the pre-signing readbacks.',
                      'All eight QCOW2 images passed read-only qemu-img checks. Neither installed boot path '
                      'reported the read-only installer warning, a kernel panic or an update worker timeout.',
                      'This run covers first installation and update only. Failed-boot rollback and retry remain pending.'])
    if version=='1.3.14':
        trace=(evidence/'arm64/first-update/boot.log').read_text()
        if 'worker query timed out' not in trace and 'ZUNO_UPDATE_UI REFUSED' not in trace:
            lines.append('No worker-status timeout or picker refusal was recorded in this ARM64 rehearsal. The intermittent timeout observed during earlier concurrent package checks remains open.')
    (evidence/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums=evidence/'Evidence-SHA256SUMS'
    paths=sorted(p for p in evidence.rglob('*') if p.is_file() and p!=sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in paths))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=evidence,check=True)
    print(len(paths),'evidence files verified')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=(*release['arches'],'authenticate','summarize'))
    parser.add_argument('--version', choices=('1.3.13','1.3.14','1.3.16'), default='1.3.13')
    args=parser.parse_args()
    version=args.version
    phase=args.phase
    if version=='1.3.14':
        current=runpy.run_path(str(scripts/'package-managed-alpha-1314.py'))
        release={**release, **current}
        package=current['package']
        evidence=current['evidence']/'clean-install'
        disks=package.parent/'ZunoOS-1314-r1-clean-rehearsal'
        index_pin='d78bf1325eec3d4335776790660cc10c8f3b9f1260f576af4fb71fdb3d1298b6'
        cms_pin='c336c1df9a1c6f0e82bd879e8d33a7be8f2043fd6068e91626ea7c6e0cfbf366'
        report_date='11 December 2026'
    if version=='1.3.16':
        current=runpy.run_path(str(scripts/'package-managed-alpha-1316.py'))
        release={**release, **current}
        package=current['package']
        evidence=current['evidence']/'clean-install'
        disks=package.parent/'ZunoOS-1316-r1-clean-rehearsal'
        index_pin=current['frozen']
        cms_pin='6737f2228a0372f0c320843fb67158868301dcb61907a504b6fc39325e948e3b'
        report_date='13 December 2026'
        artifact_count=12
        require(package.resolve(strict=True)==Path('/Volumes/Seagate/ZunoOS-managed-alpha-1.3.16-qemu-r1') and
                evidence.parent.resolve(strict=True)==Path('/Volumes/Macintosh HD2/ZunoOS/build/managed-alpha-1316-index-r1') and
                not evidence.is_symlink() and not disks.is_symlink(),'Storage paths')
        require(shutil.disk_usage(evidence.parent).free>10*2**20 and
                shutil.disk_usage(package).free>30*2**30, 'Storage headroom')
        if phase=='authenticate':
            require(not disks.exists() and not evidence.exists(),'Preserve prior runs')
        os.environ['TMPDIR']=str(package.parent)
        tempfile.tempdir=str(package.parent)
    if phase in release['arches']:
        exercise(phase)
    else:
        {'authenticate':authenticate,'summarize':summarize}[phase]()
