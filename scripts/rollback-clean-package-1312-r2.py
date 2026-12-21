"""Exercise automatic rollback on the frozen, clean-installed revision 2 trial."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

scripts = Path(__file__).resolve().parent
clean = runpy.run_path(str(scripts/'rehearse-signed-package-1312-r2.py'))
trial = runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
release = clean['release']
package = release['package']
bulk = package.parent/'ZunoOS-1312-r2-clean-rollback'
evidence = release['evidence']/'clean-automatic-rollback'
require, sha = release['require'], release['sha']


def test(arch):
    index = package/'release-index.json'
    signature = package/'release-index.cms'
    receipt = clean['read'](clean['evidence']/'package-verification.json')
    require(sha(index) == receipt['index_sha256'] == 'be1985ce2547689828b376afd13bb779e216df7b40904c6d9b1340a17e245cb4', 'Reviewed index')
    require(sha(signature) == receipt['cms_sha256'], 'Signed package identity')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'],index.read_bytes(),signature.read_bytes(),release['trust'],release['enrollment'])
    entries = {row['path']:row['sha256'] for row in clean['read'](index)['artifacts']}
    def media(name):
        path = package/'media'/arch/name
        require(sha(path)==entries[path.relative_to(package).as_posix()],name)
        return path

    signed = media('managed-alpha-update.raucb')
    rescue = media('managed-alpha-rescue.img')
    parent = clean['disks']/arch/'first-update.qcow2'
    parent_info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',parent]))
    require(Path(parent_info['full-backing-filename']).resolve()==parent.with_name('installed.qcow2').resolve(),'Clean install ancestry')
    staged_log = (clean['evidence']/arch/'first-update/boot.log').read_text()
    require('ZUNO_UPDATE_UI READY' in staged_log and 'GRUB_SELECT slot=B' not in staged_log,'Expected unbooted B')
    folder, logs = bulk/arch, evidence/arch
    folder.mkdir(parents=True)
    logs.mkdir(parents=True)
    share = folder/'picker-folder'
    share.mkdir()
    shutil.copyfile(signed,share/signed.name)
    require(sha(share/signed.name)==entries[signed.relative_to(package).as_posix()],'Picker bundle copy')
    (share/'bad.raucb').write_bytes(b'Invalid ZunoOS test bundle\n')
    trial['arm_trial'](arch,parent,folder/'trial.qcow2',logs,rescue)
    for label,source,failed in [('fallback','trial','1.3.12'),('cold-boot','fallback',None)]:
        trial['picker']['run'](arch,'restored',location=(bulk,evidence),parent_name=source,label=label,
                               failed_trial=failed,signed_bundle=signed)
    trial['audit_boot_logs'](logs)
    for label in ('fallback','cold-boot'):
        require('1.3.10 | slot A' in (logs/label/'system.txt').read_text(),label+' version and slot')
        require('update refused or failed' in (logs/label/'result.txt').read_text().lower(),label+' visible refusal')

    checks = {}
    for slot in ('A','B'):
        before = trial['hash_root'](parent,folder,0,slot)
        after = trial['hash_root'](folder/'cold-boot.qcow2',folder,0,slot)
        require(before==after and after['bytes']==2**30,'Partition changed: '+slot)
        checks[slot]=after['partition_sha256']
    inventory = package/'inventory/source-inventory.json'
    require(entries['inventory/source-inventory.json']==sha(inventory),'Inventory digest')
    expected_b = clean['read'](inventory)['architectures'][arch]['root_readback']['partition_sha256']
    require(checks['B']==expected_b,'Signed B root')
    result = dict(arch=arch,index_sha256=receipt['index_sha256'],source=str(parent),
                  failed_trial='1.3.12 B',automatic_recovery='1.3.10 A',next_cold_boot='1.3.10 A',
                  picker='Reviewed and cancelled signed update; malformed update refused on both A boots.',
                  original_and_recovered_partition_sha256=checks)
    (logs/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(arch,'automatic fallback, subsequent cold boot, picker and partition checks passed',flush=True)


def summarize():
    for arch in release['arches']:
        require(clean['read'](evidence/arch/'result.json')['automatic_recovery']=='1.3.10 A',arch)
    report = """ZunoOS Managed Alpha 1.3.12 • Signed package revision 2
Automatic rollback on a clean installation • QEMU

Architecture      Failed trial      Automatic fallback       Subsequent cold boot
x86-64 BIOS       1.3.12 B          Healthy 1.3.10 A          Healthy 1.3.10 A
ARM64 UEFI        1.3.12 B          Healthy 1.3.10 A          Healthy 1.3.10 A

Each run started from the clean-installed disk after the first desktop picker update staged B and before B had booted. A disposable child disk masked the desktop session service on B only. The fault setup preserved the existing boot order and trial counters. The bootloader selected B. The normal health check detected the missing session, rebooted the guest and the bootloader selected A automatically. A passed its health check and accepted graphical login. The next cold boot selected A directly.

In System details, both recovered desktops showed 1.3.10 | slot A. The picker listed the genuine update, displayed the install review and returned to the list on cancel. The tester then submitted a malformed bundle. That submission accounted for the only update worker on each A boot, and the picker displayed its refusal. Both tests were repeated after the cold boot. Independent SHA-256 readbacks matched both entire 1 GiB root partitions before and after the test. B also matched the signed package inventory.

Per-architecture directories contain serial logs, screen captures, and digests. The disposable disks are on Seagate. Physical ARM64 testing remains pending.
"""
    (evidence/'Verified-results.txt').write_text(report)
    sums = evidence/'Evidence-SHA256SUMS'
    files = sorted(p for p in evidence.rglob('*') if p.is_file() and p!=sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=evidence,check=True)
    print(f'{len(files)} evidence files checked')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=(*release['arches'],'summarize'))
    phase=parser.parse_args().phase
    if phase=='summarize': summarize()
    else: test(phase)
