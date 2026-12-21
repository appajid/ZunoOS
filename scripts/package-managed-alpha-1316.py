"""Package Managed Alpha 1.3.16 on Seagate, with public pre-signing receipts on HD2."""
import argparse,os,runpy,shutil,tempfile,subprocess
from pathlib import Path

scripts=Path(__file__).resolve().parent
prior=runpy.run_path(str(scripts/'package-managed-alpha-1314.py'))
common=prior['common']
build,trust,enrollment,sha,require,arches,read=(common[n] for n in
    ('build','trust','enrollment','sha','require','arches','read'))
previous=prior['package']
version='1.3.16'
target='1316-r1'
candidate='managed-alpha-1-3-16-qemu-r1'
package=previous.parent/'ZunoOS-managed-alpha-1.3.16-qemu-r1'
disks=previous.parent/'ZunoOS-1316-r1-package-tests'
evidence=build/'managed-alpha-1316-index-r1'
updates=build/'android-installer-1316-r1'
published=updates/'tester-media'
index=package/'release-index.json'
pin='312e0601b9cdd7f8f7d3eda108f2d87a42643005ade6870a16bf82bf3c00c673'
pins={'signed-tests':'ea56dbd82f3f3e4c0cac30da435a37f07aad7eedd31849d4b8ae02a54afa4830',
      'automatic-rollback':'2f78de16cfcd3ced85deb10e25317021f9cd7961920653650c9567a274ec37f3',
      'recovered-picker-retry':'0405e57dea30af79119f8b642cf6ce480224b896dd04e1a95ff12cba808a3c83'}
def freeze():
    require(sha(published/'SHA256SUMS')==pin,'Public release inventory')
    assets={n:h for h,n in (line.split('  ',1) for line in (published/'SHA256SUMS').read_text().splitlines())}
    require(len(assets)==5 and sha(published/'ZunoOS-1.3.16-QEMU-Test-Guide.md')==assets['ZunoOS-1.3.16-QEMU-Test-Guide.md'],'Public guide')
    require(sha(published/'Evidence-SHA256SUMS')=='734072d3d3d798bc5c4cd3f1edbd901ed6a5503e1f49ddc203f9efb416161a68','Tester media pin')
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=published,check=True)
    for arch in arches:
        base=read(published/(arch+'.json'))
        info=read(published/arch/'result.json')
        require(base['compressed_sha256']==assets[base['asset']] and
            base['uncompressed_sha256']==read(updates/'automatic-rollback'/arch/'source.json')['rescue_sha256']
            ==read(previous/'inventory/source-inventory.json')['architectures'][arch]['rescue']['sealed_installer_sha256'],
            'Public installer '+arch)
        require(info['proof']==read(updates/'signed-bundle-verification.json')['architectures'][arch] and
            info['proof']['bundle_sha256']==assets[info['asset']], 'Public update '+arch)
    common['freeze'](package=package,previous=previous,updates=updates,evidence=evidence,
        version=version,candidate=candidate,report_pins=pins,published=published,
        prior_digest='d78bf1325eec3d4335776790660cc10c8f3b9f1260f576af4fb71fdb3d1298b6',
        request_digest='fcec7b96b113863eb5da05b8a99dd4a7322756d853ca95c3197958485122e101',
        change='The Android installer avoids waiting on an inherited output pipe. '
        'The rollback evidence uses the 1.3.15 fallback. Optional runtime packs and apps are separate. '
        'The earlier x86-64 panic is unresolved. Use only offline disposable VMs. No physical installation. '
        'QEMU-Test-Guide.md describes the separate compressed GitHub downloads. '
        'Their original checksum list is included in inventory/GitHub-SHA256SUMS.')

frozen='fc3d1bce280036657f1ba85117dfbefb5cee741a9e9ff5ae07acf03654b88a98'

def validate_arch(arch):
    folder=evidence/'desktop'/arch
    manifest=read(package/'inventory/source-inventory.json')['architectures'][arch]['update']['manifest_sha256']
    for name,identity in [('update','A version=1.3.10'),('update-B','B version=1.3.16')]:
        text=(folder/name/'boot.log').read_text(errors='replace')
        markers=['GRUB_SELECT slot='+identity[0],'HEALTHY slot='+identity,'ZUNO_M8 LOGIN_ACTIVE']
        if name=='update':
            markers+=['ZUNO_UPDATE_UI SUBMITTED','INSTALL_WORKER_BEGIN active=A',
                'ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1',
                'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY']
        else:
            markers+=['version=1.3.16 slot=B']
        markers.append('reboot: Power down')
        pos=0
        for marker in markers:
            pos=text.index(marker,pos)+len(marker)
        require(text.count('GRUB_SELECT slot=')==1 and text.count('INSTALL_WORKER_BEGIN')==int(name=='update')
            and not any(err in text for err in ('Kernel panic','Oops:','ZUNO_UPDATE_UI REFUSED',
            'HEALTH_FAILED','reboot: Restarting system','debug-shell.service','oom-kill','worker query timed out')),name)
    root=read(folder/'root-readback.json')
    require(root==read(published/arch/'result.json')['root']==read(updates/'signed-tests'/arch/'roots.json')['B'],
            'Full partition or signed prefix changed '+arch)
    return root

def finalize():
    rows=read(index)['artifacts']
    require(len(rows)==len(set(row['path'] for row in rows))==12,'Inventory count')
    require(sha(package/'inventory/GitHub-SHA256SUMS')==pin,'GitHub release checksum list')
    detail=[]
    for arch in arches:
        root=validate_arch(arch)
        report=(evidence/'preflight'/(arch+'.serial.log')).read_text(errors='replace')
        require('ZUNO_1316_R1_READONLY_EXT4_VERIFIED '+arch in report,'Unmounted filesystem verification')
        detail.extend([arch+'   Full B SHA-256  '+root['partition_sha256'],
                       arch+'   Signed payload  '+root['prefix_sha256']])
    require(read(evidence/'preflight/verification.json')['candidate']==candidate,'Preflight identity')
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=package,check=True)
    extra=('Both complete slot B hashes match the prior 1.3.16 tests.\n'+'\n'.join(detail)+
           '\n\nThe package includes the GitHub tester guide and the checksum list for the compressed downloads. '
           'The release index covers the uncompressed installers and original signed RAUC bundles. '
           'The installer and desktop tests used separate guests. Blank-disk provisioning was not repeated. '
           'The read-only installer boot can report fsck exit 8 when automatic write access is refused. '
           'Independent offline e2fsck -fn checks of both unmounted ext4 partitions passed for both installers. '
           '\n\nTwo preliminary checks stopped during test setup. QEMU rejected a drive option, then the guests '
           'enumerated disks differently. Both checks passed after assigning fixed PCI addresses and confirming '
           'the two disk serials. The original logs are retained. The package bytes did not change.\n\n'
           'No runtime packs are included. The historical kernel panic remains open. '
           'The public prerelease is unchanged.\n\n')
    common['finalize'](package=package,evidence=evidence,version=version,target=target,
        date='13 December 2026',qualification_note=extra)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('freeze',*arches,'preflight','finalize'))
    phase=parser.parse_args().phase
    require(build.resolve(strict=True)==Path('/Volumes/Macintosh HD2/ZunoOS/build') and
            previous.resolve(strict=True)==Path('/Volumes/Seagate/ZunoOS-managed-alpha-1.3.14-qemu-r1') and
            all(not d.is_symlink() for d in (package,disks,evidence)),'Storage')
    require(shutil.disk_usage(build).free>12*2**20 and shutil.disk_usage(previous).free>12*2**30,'Free space')
    if phase!='freeze':
        require(sha(index)==frozen,'Reviewed 1.3.16 index identity')
    with tempfile.TemporaryDirectory(prefix='z16-',dir=previous.parent) as tmp:
        os.environ['TMPDIR']=tmp
        tempfile.tempdir=tmp
        paths=dict(package=package,evidence=evidence)
        if phase=='freeze':
            freeze()
        elif phase in arches:
            common['qualify'](phase,**paths,disks=disks,version=version)
        elif phase=='preflight':
            common['preflight'](**paths,target=target)
        else:
            finalize()
if __name__=='__main__':
    os.umask(0o077)
    main()
