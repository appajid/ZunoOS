"""Preflight the frozen package, then publish its reviewed offline index kit."""
import argparse
import json
import runpy
import subprocess
from pathlib import Path

scripts=Path(__file__).resolve().parent
r=runpy.run_path(str(scripts/'package-managed-alpha-1312.py'))
package,evidence,sha,arches,require=(r[k] for k in ('package','evidence','sha','arches','require'))


def preflight():
    subprocess.run(['/opt/homebrew/bin/python3',scripts/'run-managed-alpha-rc1-index-qemu.py','--candidate','1312-r1',
                    '--phase','preflight','--package',package,'--build',r['build'],'--enrollment',r['trust'],
                    '--evidence',evidence/'preflight','--expected-index-sha256',sha(package/'release-index.json'),
                    '--expected-enrollment-sha256',r['enrollment']],check=True)


def finalize():
    index=r['read'](package/'release-index.json')
    for arch in arches:
        stock=evidence/'stock-update'/arch
        proof=r['read'](evidence/(arch+'-media.json'))
        rescue=evidence/(arch+'-rescue.log')
        require(sha(rescue)==proof['rescue_log_sha256'] and 'PACKAGED_RESCUE_OK' in rescue.read_text(),rescue)
        log=(stock/'stage/control.log').read_text()
        for marker in ['GRUB_ORIGINAL_RESTORED','managed-alpha-update.raucb: OK','STAGE_COMPLETE inactive_ready=1',
                       'ZUNO_TRUST VERIFIED manifest_sha256='+proof['update']['manifest_sha256']+' payload_verity=1',
                       'INSTALL_WORKER_COMPLETE verified_exit=0','ORDER=B A','reboot: Power down']:
            require(marker in log,(arch,marker))
        boot=(stock/'boot/boot.log').read_text()
        for marker in ['GRUB_SELECT slot=B','HEALTHY slot=B version=1.3.12','LOGIN_ACTIVE','ZUNO_UPDATE_UI FILES count=1','reboot: Power down']:
            require(marker in boot,(arch,marker))
        require(boot.count('ZUNO_UPDATE_UI FILES count=1')==2 and 'INSTALL_WORKER_BEGIN' not in boot,arch)
        require('1.3.12 | slot B' in (stock/'boot/system.txt').read_text(),arch)
    fingerprint,kit_checksum=runpy.run_path(str(scripts/'prepare-1311-index-kit.py'))['publish']('1312-r1')
    size=sum(item['bytes'] for item in index['artifacts'])
    text=f"""ZunoOS 1.3.12 Managed Alpha • QEMU release package revision 1
Pre-signing qualification • 7 December 2026

PASS on x86-64 and ARM64 in QEMU. The index covers {len(index['artifacts'])} artifacts totaling {size:,} logical bytes. The update payload for each architecture is revision 2.

Rescue and installation
Both packaged rescue disks matched the digests in the previously authenticated release index. Each booted read-only in QEMU, verified its embedded signed rescue template pin and checked its operator guide. The installer provisions the 1.3.10 baseline.

Signed updates and desktop
On a disposable child of a previously provisioned stock 1.3.10 installation, each guest installed its packaged update to B using the operator-assisted path. The guest verified the exact signed manifest and verity payload. Slot B was read back against the signed root hash and selected for the next boot. Each guest then booted B normally, logged in graphically, displayed 1.3.12, listed the packaged update in the desktop picker and cancelled its review. The first x86-64 harness attempt stopped at its 120-second timeout during the write. Its log was retained. The rerun used a fresh child disk and a 600-second harness window with the identical package. Prior signed update, operator rollback and automatic rollback results are included in the package.

Release index
Independent network-disabled x86-64 and ARM64 QEMU guests mounted the package and enrolled public trust read-only. They verified the public bootstrap certificate and revocation list, index digest, checksum list, both target-specific media files and all shared artifacts. Together they covered all indexed files. The previous index signature authenticated its original index and was refused on this candidate. The offline signer rejected a wrong expected digest.

Release index SHA-256    {fingerprint}
Kit SHA256SUMS SHA-256   {kit_checksum}
Media package            {package}
Offline kit              {evidence/'Offline-Signing'}
Return public signature  {evidence/'release-index.cms'}

Pending: owner signs the release index offline with the enrolled bootstrap leaf; authenticate the returned CMS and exercise altered-index refusal in both QEMU guests. Internal Managed Alpha. Physical ARM64 testing remains pending.
"""
    (evidence/'Pre-signing-results.txt').write_text(text)
    files=sorted(p for p in evidence.rglob('*') if p.is_file() and p!=evidence/'Evidence-SHA256SUMS')
    (evidence/'Evidence-SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in files))
    subprocess.run(['/usr/bin/shasum','-a','256','-c','--quiet','Evidence-SHA256SUMS'],cwd=evidence,check=True)
    print(text,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=('preflight','finalize'))
    if p.parse_args().phase=='preflight': preflight()
    else: finalize()
