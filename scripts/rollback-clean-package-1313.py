"""Exercise a failed B trial on the selected clean-installed disk lineage."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

scripts = Path(__file__).resolve().parent
clean = runpy.run_path(str(scripts/'rehearse-signed-package-1313.py'))
trial = runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
release = clean['release']
package = clean['package']
evidence = release['evidence'] / 'clean-automatic-rollback'
bulk = package.parent / 'ZunoOS-1313-r1-clean-rollback'
require, sha, read = (clean[k] for k in ('require','sha','read'))


version = '1.3.13'
report_date = '9 December 2026'


def test(arch):
    index = package/'release-index.json'
    cms = package/'release-index.cms'
    require(sha(index)==clean['index_pin'] and sha(cms)==clean['cms_pin'], 'Reviewed signed package')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'],index.read_bytes(),cms.read_bytes(),release['trust'],release['enrollment'])
    document = read(index)
    require(document['version']==version and document['candidate']==release['candidate'], 'Signed candidate')
    entries = {row['path']:row['sha256'] for row in document['artifacts']}
    inventory = package/'inventory/source-inventory.json'
    require(sha(inventory)==entries['inventory/source-inventory.json'], 'Signed inventory')
    spec = read(inventory)['architectures'][arch]
    rescue = package/'media'/arch/'managed-alpha-rescue.img'
    bundle = rescue.with_name('managed-alpha-update.raucb')
    for path in (rescue,bundle):
        require(sha(path)==entries[path.relative_to(package).as_posix()],str(path))
    source = clean['disks']/arch/'first-update.qcow2'
    ancestry = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',source]))
    require([Path(row['filename']).resolve() for row in ancestry]==[source,source.with_name('installed.qcow2')],
            'Staged update must descend from the standalone clean installation')
    prev = clean['evidence']/arch
    staged = (prev/'first-update/boot.log').read_text()
    require('GRUB_SELECT slot=B' not in staged and 'ZUNO_UPDATE_UI READY' in staged and
            'ZUNO_TRUST VERIFIED manifest_sha256='+spec['update']['manifest_sha256']+' payload_verity=1' in staged,
            'Expected a signed update staged on unbooted B')
    folder, out = bulk/arch, evidence/arch
    folder.mkdir(parents=True)
    out.mkdir(parents=True)
    share = folder/'picker-folder'
    share.mkdir()
    shutil.copyfile(bundle,share/bundle.name)
    require(sha(share/bundle.name)==entries[bundle.relative_to(package).as_posix()],'Picker input')
    (share/'bad.raucb').write_bytes(b'Invalid ZunoOS rehearsal bundle\n')
    trial['arm_trial'](arch,source,folder/'trial.qcow2',out,rescue)
    print(arch,'unconfirmed B armed; original boot order and counters preserved',flush=True)
    for label,parent,failed in [('fallback','trial',version),('cold-boot','fallback',None)]:
        trial['picker']['run'](arch,'restored',location=(bulk,evidence),parent_name=parent,label=label,
                               failed_trial=failed,signed_bundle=bundle)
        require('1.3.10 | slot A' in (out/label/'system.txt').read_text(), 'Visible A desktop')
        print(arch,label,'picker review, cancellation and refusal checked',flush=True)
    trial['audit_boot_logs'](out,trial_version=version)
    final = folder/'cold-boot.qcow2'
    hashes = {}
    for slot,size in [('A',0),('B',spec['root_bytes'])]:
        before = trial['hash_root'](source,folder,size,slot)
        after = trial['hash_root'](final,folder,size,slot)
        require(before==after and after['bytes']==2**30, slot+' partition changed')
        if slot=='B':
            require(after['prefix_sha256']==spec['root_sha256'] and after==read(prev/'result.json')['root_readback'],
                    'Packaged B readback')
        hashes[slot]=after
    release['write'](out/'result.json',dict(architecture=arch,staged_source=str(source),index_sha256=clean['index_pin'],
        failed_trial=version+' B',automatic_recovery='1.3.10 A',next_cold_boot='1.3.10 A',
        picker='Signed bundle reviewed and cancelled; malformed bundle submitted and refused on both A boots.',
        unchanged_partitions=hashes))
    print(arch,'rollback and full partition readbacks passed',flush=True)


def verify_1316_run(arch, result):
    folder, out = bulk/arch, evidence/arch
    fixture=(out/'fixture.log').read_text()
    require('SIGNED_B_TRIAL_SESSION_FAULT_ARMED' in fixture and 'ORDER=B A' in fixture and
            'B_TRY=0' in fixture and 'B_OK=1' in fixture, 'Unconfirmed B fixture')
    require(result['index_sha256']==clean['index_pin'] and result['failed_trial']==version+' B',
            'Unexpected trial receipt')
    require(result['unchanged_partitions']['B']==read(clean['evidence']/arch/'result.json')['root_readback'],
            'B must match the successful clean-install B')
    for label in ('fallback','cold-boot'):
        directory=out/label
        boot=(directory/'boot.log').read_text()
        require(boot.count('HEALTH_FAILED')==int(label=='fallback') and
                boot.count('ZUNO_UPDATE_UI SUBMITTED')==1 and
                'version=1.3.10 slot=A' in boot and
                not any(err in boot for err in ('Kernel panic','Oops:', 'worker query timed out',
                            'EXT4-fs error','SQUASHFS error','oom-kill','fsck exited with status code 8')),
                'Unexpected boot or picker failure '+label)
        require('managed-alpha-update.raucb' in (directory/'review-managed-alpha-update.raucb.txt').read_text().lower()
                and 'update refused or failed' in (directory/'result.txt').read_text().lower(),
                'Desktop confirmation and refusal '+label)
    chain=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',folder/'cold-boot.qcow2']))
    expected=[folder/(name+'.qcow2') for name in ('cold-boot','fallback','trial')]
    expected.extend(clean['disks']/arch/(name+'.qcow2') for name in ('first-update','installed'))
    require([Path(x['filename']).resolve() for x in chain]==expected and
            all(not d.stat().st_mode & 0o222 for d in expected),'Read-only rollback lineage')
    for path in expected[:3]:
        subprocess.run(['qemu-img','check','-q','-f','qcow2',path],check=True)


def summarize():
    lines=[f'ZunoOS {version} Managed Alpha | Clean-install automatic rollback | {report_date}','']
    for arch in release['arches']:
        result=read(evidence/arch/'result.json')
        require(result['architecture']==arch and result['automatic_recovery']==result['next_cold_boot']=='1.3.10 A',arch)
        trial['audit_boot_logs'](evidence/arch,trial_version=version)
        if version=='1.3.16':
            verify_1316_run(arch,result)
        lines += [f'{arch} QEMU passed. Failed {version} B → one automatic restart → healthy 1.3.10 A. The next cold boot selected A directly.']
    lines += ['', 'Each VM used a disposable copy of the clean-installed disk immediately after the first signed picker update staged B. The fixture masked zuno-session.service only for B and checked that the GRUB order and trial counters were unchanged. The guest received its normal encrypted-disk unlocks. The guest health check initiated the reboot and GRUB selected A automatically.',
              'Graphical login and System details confirmed 1.3.10 on A. On both the recovery boot and the following cold boot, the desktop picker listed the genuine update, displayed its install review, and returned to the list on cancel. A malformed bundle was then submitted and visibly refused. This was the only update worker on each A boot.',
              f'Both entire 1 GiB root partitions matched their pre-fault SHA-256 readbacks. The B payload matched the signed {version} inventory.',
              '', 'Release index SHA-256  '+clean['index_pin'],'Disposable QEMU disks  '+str(bulk),'Physical ARM64 testing remains pending.']
    if version=='1.3.16':
        lines.extend(['Public CMS SHA-256  '+clean['cms_pin'],
                      'The six disposable overlays passed qemu-img checks. Both disk chains lead to the original staged clean installs.',
                      'The fault was a simulated desktop startup failure. Only the read-only rescue media reported fsck exit 8. '
                      'The slot B fault remains on the test overlays. Retrying the update needs a fresh child with that fault removed.',
                      'The earlier ARM64 provisioning refusal remains open. This rehearsal used the successful fresh installation.'])
    (evidence/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums=evidence/'Evidence-SHA256SUMS'
    files=sorted(p for p in evidence.rglob('*') if p.is_file() and p!=sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=evidence,check=True)
    print(len(files),'evidence files verified')


def clean_1314_paths():
    current=runpy.run_path(str(scripts/'package-managed-alpha-1314.py'))
    release={**current['common'],**current}
    package=current['package']
    evidence=current['evidence']/'clean-automatic-rollback'
    bulk=package.parent/'ZunoOS-1314-r1-clean-rollback'
    clean_run={**clean, 'index_pin':'d78bf1325eec3d4335776790660cc10c8f3b9f1260f576af4fb71fdb3d1298b6',
           'cms_pin':'c336c1df9a1c6f0e82bd879e8d33a7be8f2043fd6068e91626ea7c6e0cfbf366',
           'disks':package.parent/'ZunoOS-1314-r1-clean-rehearsal',
           'evidence':current['evidence']/'clean-install'}
    return clean_run, release, package, evidence, bulk


def clean_1316_paths():
    current=runpy.run_path(str(scripts/'package-managed-alpha-1316.py'))
    release={**current['common'],**current}
    package=current['package']
    evidence=current['evidence']/'clean-automatic-rollback'
    bulk=package.parent/'ZunoOS-1316-r1-clean-rollback'
    clean_run={**clean, 'index_pin':current['frozen'],
           'cms_pin':'6737f2228a0372f0c320843fb67158868301dcb61907a504b6fc39325e948e3b',
           'disks':package.parent/'ZunoOS-1316-r1-clean-rehearsal',
           'evidence':current['evidence']/'clean-install'}
    require(package.resolve(strict=True)==Path('/Volumes/Seagate/ZunoOS-managed-alpha-1.3.16-qemu-r1') and
            evidence.parent.resolve(strict=True)==Path('/Volumes/Macintosh HD2/ZunoOS/build/managed-alpha-1316-index-r1') and
            not any(d.is_symlink() for d in (bulk,evidence,clean_run['disks'],clean_run['evidence'])), 'Storage paths')
    require(shutil.disk_usage(package).free>8*2**30 and shutil.disk_usage(evidence.parent).free>10*2**20,'Free space')
    require(sha(clean_run['evidence']/'Evidence-SHA256SUMS')==
            '6062dd903de27d20ea0e8aacedca67598ea94ba155e87ee7d5a5ae1c3b8d3ce0','Clean-install evidence pin')
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=clean_run['evidence'],check=True)
    receipt=read(clean_run['evidence']/'package-verification.json')
    require(receipt==dict(candidate=release['candidate'],verified_artifacts=12,
            index_sha256=clean_run['index_pin'],cms_sha256=clean_run['cms_pin']),'Clean package receipt')
    os.environ['TMPDIR']=str(package.parent)
    tempfile.tempdir=str(package.parent)
    return clean_run, release, package, evidence, bulk


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=(*release['arches'],'summarize'))
    parser.add_argument('--version',choices=('1.3.13','1.3.14','1.3.16'),default='1.3.13')
    args=parser.parse_args()
    phase,version=args.phase,args.version
    if version=='1.3.14':
        clean,release,package,evidence,bulk=clean_1314_paths()
        report_date='11 December 2026'
    if version=='1.3.16':
        clean,release,package,evidence,bulk=clean_1316_paths()
        report_date='13 December 2026'
    if phase=='summarize':
        summarize()
    else:
        test(phase)
