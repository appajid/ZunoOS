"""Provision blank QEMU disks from the signed r2 package and exercise its first update."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
release = runpy.run_path(str(scripts / 'package-picker-installer-1312.py'))
picker = release['picker']
package = release['package']
evidence = release['evidence'] / 'clean-install'
disks = package.parent / 'ZunoOS-1312-r2-clean-rehearsal'
sha = release['sha']
require = release['require']


def read(path):
    return json.loads(path.read_bytes())


def exercise(arch):
    receipt = read(evidence / 'package-verification.json')
    require(receipt['candidate'] == release['candidate'] and receipt['verified_artifacts'] == 10, 'Package verification missing')
    require(receipt['index_sha256'] == sha(package / 'release-index.json') and
            receipt['cms_sha256'] == sha(package / 'release-index.cms'), 'Package identity changed')
    disks.mkdir(exist_ok=True)
    picker['clean']['install'](arch, bulk=disks, report=evidence, package=package)
    picker['desktop'](arch, 'installed', 'first-update', location=(disks, evidence), media_package=package)
    audit(arch)


def audit(arch):
    out = evidence / arch
    inventory = read(package / 'inventory/source-inventory.json')['architectures'][arch]
    install = (out / 'install.log').read_text()
    pin = inventory['rescue']['signed_pin_sha256']
    for mark in (f'RESCUE_PIN_VERIFIED arch={arch} sha256={pin}', f'M12_INSTALL_COMPLETE arch={arch}',
                 'PROVISION_RC=0', 'FULL_EXPORT_MATCH', 'reboot: Power down'):
        require(mark in install, mark)

    folder = disks / arch
    for name,size in [('workspace',16*1024**3),('installed',8900*1024**2)]:
        info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',folder/(name+'.qcow2')]))
        require('backing-filename' not in info and info['virtual-size'] == size, 'Standalone '+name)
    for child,parent in [('first-update','installed'),('first-update-B','first-update')]:
        image = folder/(child+'.qcow2')
        info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',image]))
        require(not image.stat().st_mode & 0o222 and Path(info['full-backing-filename']).resolve() ==
                (folder/(parent+'.qcow2')).resolve(), 'Boot disk lineage')

    before = out / 'first-update'
    log = (before / 'boot.log').read_text()
    manifest = inventory['manifest_sha256']
    markers = ['HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
               'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb',
               f'ZUNO_TRUST VERIFIED manifest_sha256={manifest} payload_verity=1','INSTALL_WORKER_COMPLETE verified_exit=0',
               'ZUNO_UPDATE_UI READY','reboot: Power down']
    offset = 0
    for marker in markers:
        offset = log.index(marker,offset) + len(marker)
    require(log.count('INSTALL_WORKER_BEGIN')==1 and 'debug-shell.service' not in log,'Unexpected update path')
    require('managed-alpha-update.raucb' in (before/'review.txt').read_text().lower(), 'Picker review')
    require('update verified' in (before/'ready.txt').read_text().lower(), 'Picker confirmation')
    after = out / 'first-update-B'
    boot = (after/'boot.log').read_text()
    for marker in ('GRUB_SELECT slot=B','HEALTHY slot=B version=1.3.12','LOGIN_ACTIVE','reboot: Power down'):
        require(marker in boot,marker)
    require('1.3.12 | slot B' in (after/'system.txt').read_text(), 'System details')
    hash_root = runpy.run_path(str(scripts / 'audit-desktop-update-trial.py'))['hash_root']
    actual = hash_root(folder/'first-update-B.qcow2',folder,0,'B')
    expected = inventory['root_readback']
    require(all(actual[k]==expected[k] for k in ('offset','bytes','partition_sha256')), 'B partition readback')
    result = dict(architecture=arch,blank_install=True,export_bytes_compared=8900*1024**2,initial='1.3.10 A',
                  update_method='desktop picker',manifest_sha256=manifest,after_cold_boot='1.3.12 B',
                  slot_B_partition_sha256=actual['partition_sha256'],slot_B_bytes=actual['bytes'])
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(f'{arch} clean installation, desktop update, B boot and partition readback passed',flush=True)


def summarize():
    for arch in release['arches']:
        result = read(evidence/arch/'result.json')
        require(result['architecture']==arch and result['after_cold_boot']=='1.3.12 B',arch)
    receipt = read(evidence/'package-verification.json')
    text = f"""ZunoOS Managed Alpha 1.3.12 • Signed package revision 2
Clean-install and first desktop-update rehearsal

x86-64 BIOS (QEMU)    PASS    Blank install → 1.3.10 A → desktop picker → 1.3.12 B
ARM64 UEFI (QEMU)     PASS    Blank install → 1.3.10 A → desktop picker → 1.3.12 B

The host authenticated the release index using the enrolled bootstrap certificate and verified all ten indexed artifacts. Each packaged installer booted read-only and checked its production rescue template pin before provisioning a new installation. Each exported disk matched the full 9,332,326,400-byte provisioned image.

From graphical login on A, the tester opened System details, selected managed-alpha-update.raucb in the desktop picker and confirmed installation. Each guest authenticated its architecture-specific manifest and verity payload, and the desktop displayed “Update verified”. Following graphical shutdown and a cold boot, GRUB selected B, the health check passed, graphical login succeeded, and System details displayed “1.3.12 | slot B”. An independent readback matched the complete 1 GiB B partition to the reference digest in the authenticated package inventory on each architecture.

Index SHA-256       {receipt['index_sha256']}
Public CMS SHA-256  {receipt['cms_sha256']}
Media and disposable QEMU disks are on Seagate. Per-architecture receipts, serial logs and desktop screenshots are on Macintosh HD2. Physical ARM64 testing remains pending.
"""
    (evidence/'Verified-results.txt').write_text(text)
    sums = evidence/'Evidence-SHA256SUMS'
    files = sorted(p for p in evidence.rglob('*') if p.is_file() and p != sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=evidence,check=True)
    print(f'{len(files)} evidence files checked')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=(*release['arches'],'summarize'))
    phase = parser.parse_args().phase
    if phase == 'summarize': summarize()
    else: exercise(phase)
