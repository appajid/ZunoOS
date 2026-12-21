"""Retry the signed desktop update on the clean installation that recovered to A."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
rollback = runpy.run_path(str(scripts/'rollback-clean-package-1313.py'))
clear_fault = runpy.run_path(str(scripts/'retry-clean-package-1312-r2.py'))['clear_fault']
clean, release, package = (rollback[k] for k in ('clean','release','package'))
require, sha, read = (clean[k] for k in ('require','sha','read'))
evidence = release['evidence']/'clean-picker-retry'
bulk = package.parent/'ZunoOS-1313-r1-clean-picker-retry'


version = '1.3.13'
report_date = '9 December 2026'


def test(arch):
    index, cms = package/'release-index.json', package/'release-index.cms'
    require(sha(index)==clean['index_pin'] and sha(cms)==clean['cms_pin'], 'Signed package identity')
    verifier = release['r']
    verifier['verify']['check_index_bytes'](verifier['openssl'],index.read_bytes(),cms.read_bytes(),release['trust'],release['enrollment'])
    document = read(index)
    require(document['version']==version and document['candidate']==release['candidate'], 'Signed candidate')
    entries = {row['path']:row['sha256'] for row in document['artifacts']}
    inventory = package/'inventory/source-inventory.json'
    for path in (inventory,package/'media'/arch/'managed-alpha-rescue.img',package/'media'/arch/'managed-alpha-update.raucb'):
        require(sha(path)==entries[path.relative_to(package).as_posix()],path)
    spec = read(inventory)['architectures'][arch]
    prior = read(rollback['evidence']/arch/'result.json')
    recovered = rollback['bulk']/arch/'cold-boot.qcow2'
    reference = clean['disks']/arch/'first-update.qcow2'
    require(prior['next_cold_boot']=='1.3.10 A' and prior['index_sha256']==clean['index_pin'] and
            Path(prior['staged_source'])==reference, 'Recovered A source')
    rollback['trial']['audit_boot_logs'](rollback['evidence']/arch,trial_version=version)
    chain = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',recovered]))
    expected = [recovered,recovered.with_name('fallback.qcow2'),recovered.with_name('trial.qcow2'),reference,reference.with_name('installed.qcow2')]
    require([Path(row['filename']).resolve() for row in chain]==expected and
            all(not path.stat().st_mode & 0o222 for path in expected), 'Frozen clean-install recovery lineage')
    directory, out = bulk/arch, evidence/arch
    directory.mkdir(parents=True)
    out.mkdir(parents=True)
    clear_fault(arch,directory,out,recovered,reference,media_package=package)
    print(arch,'recovered disk prepared; GRUB environment preserved', flush=True)
    manifest = spec['update']['manifest_sha256']
    clean['picker']['desktop'](arch,'recovered','retry',location=(bulk,evidence),media_package=package,
                              update_manifest=manifest,updated_version=version)
    for label,slot,markers in [
        ('retry','A',['HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
                      'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb',
                      'ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1',
                      'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY','reboot: Power down']),
        ('retry-B','B',['CONFIRM_MARKED slot=B',f'HEALTHY slot=B version={version}','LOGIN_ACTIVE','reboot: Power down'])]:
        trace = (out/label/'boot.log').read_text()
        require(re.findall(r'GRUB_SELECT slot=([AB])',trace)==[slot] and 'HEALTH_FAILED' not in trace, 'Unexpected boot sequence')
        require(trace.count('INSTALL_WORKER_BEGIN')==int(slot=='A'), 'Unexpected installation count')
        pos=0
        for marker in markers:
            pos=trace.index(marker,pos)+len(marker)
    require(f'{version} | slot B' in (out/'retry-B/system.txt').read_text(),'Visible B identity')
    root = rollback['trial']['hash_root'](directory/'retry-B.qcow2',directory,spec['root_bytes'],'B')
    require(root['prefix_sha256']==spec['root_sha256'] and root==prior['unchanged_partitions']['B'], 'Installed B readback')
    if version=='1.3.16':
        require('GRUB_CONFIG_RESTORED_RECOVERED_ENV_PRESERVED' in (out/'clear-fault.log').read_text(),
                'Recovery environment not preserved')
        for label in ('retry','retry-B'):
            boot=(out/label/'boot.log').read_text()
            require(not any(x in boot for x in ('reboot: Restarting system','Kernel panic','Oops:', 'worker query timed out',
                        'ZUNO_UPDATE_UI REFUSED','oom-kill','EXT4-fs error','SQUASHFS error','fsck exited with status code 8')),
                    'Unexpected guest fault '+label)
        require('1.3.10 | slot A' in (out/'retry/system.txt').read_text() and
                'update verified' in (out/'retry/ready.txt').read_text().lower() and
                'Requested from slot A' in (out/'retry-B/system.txt').read_text(), 'Picker status')
    release['write'](out/'result.json',dict(arch=arch,source=str(recovered),recovered='1.3.10 A',after_retry=version+' B',
                    signed_manifest_sha256=manifest,index_sha256=clean['index_pin'],root_readback=root))
    print(arch,'signed desktop retry, confirmed B boot, graphical login and root readback passed',flush=True)


def summarize():
    lines = [f'ZunoOS Managed Alpha {version} | Desktop picker retry after clean-install rollback',report_date,'']
    for arch in release['arches']:
        record = read(evidence/arch/'result.json')
        require(record['arch']==arch and record['after_retry']==version+' B',arch)
        lines += [f'{arch} QEMU passed. Recovered 1.3.10 A → signed desktop picker update → confirmed {version} B.',
                  'Installed B payload SHA-256  '+record['root_readback']['prefix_sha256'],'']
    lines += ['Each test started on a disposable child of the disk that cold-booted A after the failed B trial. The harness removed the injected desktop-session fault by restoring the original GRUB configuration. It compared the recovered GRUB environment before and after that change, including its slot order and trial counters.',
              f'After graphical login on A, the desktop picker reviewed and submitted the packaged update. Each guest authenticated its signed manifest and verity payload. One installation completed and the picker displayed “Update verified”. After a graphical shutdown and cold boot GRUB selected B directly, its health check confirmed the boot, and System details displayed “{version} | slot B” after login.',
              'On each guest the installed B payload matched the signed release inventory. The full B partition also matched the clean-install reference.',
              '', 'Release index SHA-256  '+clean['index_pin'],'Bulk test disks  '+str(bulk),'Physical ARM64 testing remains pending.']
    if version=='1.3.16':
        lines.extend(['Public CMS SHA-256  '+clean['cms_pin'],''])
        for arch in release['arches']:
            out=evidence/arch
            record=read(out/'result.json')
            require(record['index_sha256']==clean['index_pin'] and
                    record['root_readback']==read(clean['evidence']/arch/'result.json')['root_readback'],
                    'Expected the original clean-install B partition')
            require(record['signed_manifest_sha256']==read(package/'inventory/source-inventory.json')
                    ['architectures'][arch]['update']['manifest_sha256'],'Unexpected manifest')
            path=bulk/arch/'retry-B.qcow2'
            chain=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',path]))
            overlays=[bulk/arch/(name+'.qcow2') for name in ('retry-B','retry','recovered')]
            parents=[rollback['bulk']/arch/(name+'.qcow2') for name in ('cold-boot','fallback','trial')]
            parents.extend(clean['disks']/arch/(name+'.qcow2') for name in ('first-update','installed'))
            require([Path(row['filename']).resolve() for row in chain]==overlays+parents and
                    all(not img.stat().st_mode & 0o222 for img in overlays+parents),'Read-only retry lineage')
            for img in overlays:
                subprocess.run(['qemu-img','check','-q','-f','qcow2',img],check=True)
            lines.append(arch+' full slot B SHA-256  '+record['root_readback']['partition_sha256'])
            if 'fsck exited with status code 8' in (out/'clear-fault.log').read_text():
                lines.append(arch+' reported fsck exit 8 on the read-only rescue medium only.')
        lines.extend(['All six retry overlays passed qemu-img checks. No extra restart, health failure, '
                      'kernel panic or update worker timeout appeared on the installed boots.',
                      'The earlier ARM64 provisioning refusal remains open. This test used the successful '
                      'fresh installation and did not repeat provisioning.'])
    (evidence/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums=evidence/'Evidence-SHA256SUMS'
    files=sorted(p for p in evidence.rglob('*') if p.is_file() and p!=sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=evidence,check=True)
    print(len(files),'evidence files verified')


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=(*release['arches'],'summarize'))
    p.add_argument('--version',choices=('1.3.13','1.3.14','1.3.16'),default='1.3.13')
    args=p.parse_args()
    version,phase=args.version,args.phase
    if version=='1.3.14':
        clean,release,package,rollback_logs,rollback_disks=rollback['clean_1314_paths']()
        rollback={**rollback,'evidence':rollback_logs,'bulk':rollback_disks}
        evidence=release['evidence']/'clean-picker-retry'
        bulk=package.parent/'ZunoOS-1314-r1-clean-picker-retry'
        report_date='11 December 2026'
    if version=='1.3.16':
        clean,release,package,rollback_logs,rollback_disks=rollback['clean_1316_paths']()
        rollback={**rollback,'evidence':rollback_logs,'bulk':rollback_disks}
        evidence=release['evidence']/'clean-picker-retry'
        bulk=package.parent/'ZunoOS-1316-r1-clean-picker-retry'
        report_date='13 December 2026'
        require(not any(d.is_symlink() for d in (evidence,bulk,rollback_logs,rollback_disks)), 'Storage paths')
        require(sha(rollback_logs/'Evidence-SHA256SUMS')==
                '7a7b1440c4fb7d33930ed2a106f4755948f7f9beafcba8d690bd2ca1a4192d27','Rollback evidence pin')
        subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=rollback_logs,check=True)
    if phase=='summarize':
        summarize()
    else:
        test(phase)
