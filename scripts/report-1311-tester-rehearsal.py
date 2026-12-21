"""Derive the tester rehearsal results from the two completed runs."""
import configparser
import json
import os
from pathlib import Path
import re
import runpy

setup = runpy.run_path(str(Path(__file__).with_name('rehearse-1311-clean-install.py')))
package, report, disks = (setup[k] for k in ('PACKAGE','REPORT','BULK'))
sha = setup['support']['sha']


def require(value, message):
    if not value:
        raise ValueError(message)


def evidence():
    os.umask(0o077)
    signed_index = '7470b9c33372e804ca5a858abf1fb0c79afec228d325bceefa9799d4049bddd7'
    signature = '9f9a91539cbaf36a8de46ca032c4bcf24bb3b68ed62928707edf207d60839e57'
    require(sha(package/'release-index.json') == signed_index and sha(package/'release-index.cms') == signature,
            'Unexpected distribution index or signature')
    verified = json.loads((report/'host-verification.txt').read_bytes())
    require(verified == {'candidate':'managed-alpha-1-3-11-qemu-storage-r1','verified_artifacts':9}, 'Host check')
    index = json.loads((package/'release-index.json').read_bytes())
    artifacts = {a['path']:a['sha256'] for a in index['artifacts']}
    details = {}
    expected = json.loads((report.parent/'fresh-recovery-1311-r1/Verified-inputs.json').read_bytes())
    for arch in ('amd64','arm64'):
        out = report/arch
        def readlog(name, *markers):
            text = (out/name).read_text(errors='replace')
            for m in markers:
                require(m in text, f'{arch}/{name}: missing {m}')
            return text
        readlog('prepare.log', 'No supported ext4 ZUNOWORK workspace', 'STEP_RC=0', 'reboot: Power down')
        created = readlog('install.log','ZUNO_TRUST RESCUE_PIN_VERIFIED','M12_INSTALL_PHASE copy_verified',
                          'M12_INSTALL_PHASE encryption_and_recovery_created','M12_INSTALL_PHASE state_finalized',
                          f'M12_INSTALL_COMPLETE arch={arch}', 'PROVISION_RC=0', 'state_bytes=6979321856',
                          'FULL_EXPORT_MATCH','reboot: Power down')
        binding = re.search(r'BINDING_CREATED sha256=([0-9a-f]{64})', created)[1]
        require(binding+'  installed.binding' in created, 'Binding readback')
        proof = expected['architectures'][arch]
        require(proof['bundle_sha256'] == artifacts[f'media/{arch}/managed-alpha-update.raucb'], 'Bundle identity')
        manifest = report.parent/'fresh-retention-ab-r1'/arch/'update-manifest.raucm'
        require(sha(manifest) == proof['manifest_sha256'], 'Manifest identity')
        ini = configparser.ConfigParser()
        ini.read(manifest)
        root = ini['image.rootfs']['sha256']
        readlog('stage/control.log', 'GRUB_ORIGINAL_RESTORED','managed-alpha-update.raucb: OK',
                f'ZUNO_TRUST VERIFIED manifest_sha256={proof["manifest_sha256"]} payload_verity=1',
                'INSTALL_WORKER_COMPLETE verified_exit=0','STAGE_COMPLETE inactive_ready=1 reboot_required=1',
                root+'  -','ORDER=B A','reboot: Power down')
        system = {}
        for slot,version in [('A','1.3.10'),('B','1.3.11')]:
            tag='desktop-'+slot
            log=readlog(tag+'/boot.log', 'GREETER_FRAME','LOGIN_ACTIVE','FADE_IN_COMPLETE',
                        f'HEALTHY slot={slot} version={version}',f'version={version} slot={slot}','reboot: Power down')
            require('debug-shell.service' not in log, 'Ordinary boot required')
            require((disks/arch/(tag+'.qcow2')).stat().st_mode & 0o222 == 0, 'Incomplete boot')
            readlog(tag+'/system.txt',version+' | slot '+slot)
            require((out/tag/'system.png').stat().st_size>0,'Screenshot')
            system[slot] = version
        details[arch] = dict(installation_binding_sha256=binding, bundle_sha256=proof['bundle_sha256'],
                             verified_slot_B_root_sha256=root, desktop_system_details=system)
    result = dict(candidate=verified['candidate'],index_sha256=signed_index,public_cms_sha256=signature,
                  indexed_artifacts=9,export_compared_bytes_per_architecture=9332326400,architectures=details,
                  update_access='operator-assisted on disposable QEMU overlay',physical_arm64='pending')
    (report/'Results.json').write_text(json.dumps(result,indent=2)+'\n')
    paths = sorted(p for p in report.rglob('*') if p.is_file() and p.name not in ('SHA256SUMS','.DS_Store'))
    (report/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(report)}\n' for p in paths))


if __name__=='__main__':
    evidence()
