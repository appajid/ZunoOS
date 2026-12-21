"""Publish RC2 R2 admission evidence after verifying completed QEMU cases."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GATE = runpy.run_path(str(ROOT/'scripts/run-rc2-install-recovery.py'))
TRUST, sha, require = (GATE[k] for k in ('TRUST','sha','require'))
evaluate = runpy.run_path(str(ROOT/'scripts/release_readiness.py'))['evaluate']


def dump(path, data):
    path.write_text(json.dumps(data,indent=2)+'\n')


# Recheck the observable milestones from the serial traces at publication time.
MARKERS = {
    'rescue.serial.log': ('ALPHA_RESCUE_WRONG_PIN_REFUSED', 'ALPHA_PROVISION_EXIT=0',
                         'ALPHA_RESCUE_ENCRYPTED_IMAGE_AND_BOTH_SLOTS_OK','RC2_RECOVERY_FRESH_EXPORT_0_END'),
    'ordinary-A.serial.log': ('GRUB_SELECT slot=A','HEALTHY slot=A version=1.3.1 frame=1'),
    '01-mid-write.serial.log': ('GRUB_SELECT slot=A','60% Copying image to rootfs.1','RC2_RECOVERY_FLUSH_PARTIAL_0_END'),
    '02-recovered-A-retry.serial.log': ('GRUB_SELECT slot=A','RC2_RECOVERY_PARTIAL_B_0_END',
        'STAGE_INTERRUPTED reboot_allowed=0','INSTALL_WORKER_COMPLETE verified_exit=0','RC2_RECOVERY_REPAIRED_B_0_END'),
    '03-unbootable-B-fallback.serial.log': ('GRUB_SELECT slot=B','unknown filesystem','GRUB_SELECT slot=A',
        'RC2_RECOVERY_PRESERVED_0_END','RC2_RECOVERY_FAILED_B_0_END'),
    '04-healthy-B-rollback.serial.log': ('HEALTHY slot=B version=1.3.1','RC2_RECOVERY_PRESERVED_0_END','RC2_RECOVERY_ROLLBACK_0_END'),
    '05-cold-rollback-A.serial.log': ('HEALTHY slot=A version=1.3.1','RC2_RECOVERY_PRESERVED_0_END',
        'RC2_RECOVERY_BOTH_HEALTHY_0_END','reboot: Power down'),
}


def publish(recovery, fresh, arm64_fresh=None):
    package = TRUST['PACKAGE']
    previous = package.with_name(package.name+'-Trust-Updates-Gate')
    archive = package.with_name(package.name+'-Installation-Recovery-Gate')
    require(not archive.exists(), 'Admission archive already exists')
    verified = TRUST['AUTH']['signed_r2_evidence']()
    checklist = json.loads((previous/'admission-checklist.json').read_bytes())
    candidate = checklist['candidate_id']
    prior = evaluate(checklist,previous,'qemu-alpha',candidate)
    require(prior == json.loads((previous/'admission-result.json').read_bytes()), 'Previous evaluation mismatch')
    remaining = [r['gate'] for r in prior['blockers'] if r['gate']!='install-recovery']
    require(len(remaining)+1==len(prior['blockers']), 'Previous gate state mismatch')
    with tempfile.TemporaryDirectory(prefix='.rc2-gate-publish-',dir=archive.parent) as temp:
        staging = Path(temp)/'public'
        staging.mkdir()
        records = {}
        for arch, data in verified['architectures'].items():
            records[arch] = {}
            for name, base, required_logs in (
                ('installation',arm64_fresh if arch=='arm64' and arm64_fresh else fresh,{'rescue.serial.log','ordinary-A.serial.log'}),
                ('recovery',recovery,{'01-mid-write.serial.log','02-recovered-A-retry.serial.log',
                '03-unbootable-B-fallback.serial.log','04-healthy-B-rollback.serial.log','05-cold-rollback-A.serial.log'}),
            ):
                folder=base/arch
                record=json.loads((folder/'verified.json').read_bytes())
                require(record['result']=='verified' and record['architecture']==arch and
                        record['root_sha256']==data['updates']['root_sha256'] and
                        set(record['logs'])==required_logs,'Case does not match the signed candidate')
                if name=='recovery':
                    require(record['signed_bundle_sha256']==data['updates']['signed_bundle_sha256'] and
                            record['index_sha256']==TRUST['AUTH']['R2_INDEX_SHA'] and
                            record['old_request']!=record['retry_request'],'Update proof mismatch')
                else:
                    require(record['rescue_sha256']==data['rescue']['signed_rescue_sha256'] and
                            record['cold_boot_slot']=='A' and record['version']=='1.3.1','Fresh install mismatch')
                for log, digest in record['logs'].items():
                    require(sha(folder/log)==digest,'Serial evidence changed')
                    trace=(folder/log).read_bytes()
                    cursor=0
                    for marker in MARKERS[log]:
                        pos=trace.find(marker.encode(),cursor)
                        require(pos>=0,f'{arch} {log} lacks {marker}')
                        cursor=pos+len(marker)
                    shutil.copyfile(folder/log,staging/f'{arch}-{log}')
                records[arch][name]=record
        require(set(records)=={'amd64','arm64'},'Missing architecture')
        for gate in checklist['gates']:
            if gate['status']=='passed':
                ref=gate['proof']
                require(sha(previous/ref['path'])==ref['sha256'],'Previous proof mismatch')
                shutil.copyfile(previous/ref['path'],staging/ref['path'])
        proof = staging/'proof-install-recovery.json'
        dump(proof,{'candidate_id':candidate,'gate':'install-recovery','result':'verified','synthetic':False,
             'architectures':sorted(records),'physical_arm64':'pending','signed_index_sha256':TRUST['AUTH']['R2_INDEX_SHA'],
             'signed_index_cms_sha256':TRUST['AUTH']['R2_CMS_SHA'],'qemu':records,
             'state_contract':'Existing encrypted schema 1. No cross-schema migration qualified.'})
        row=next(r for r in checklist['gates'] if r['id']=='install-recovery')
        row.update({'status':'passed','notes':'Fresh signed rescue installation, recovery-key A boot, interrupted inactive write, signed retry, failed B boot fallback and operator rollback passed on both QEMU profiles with schema-1 state.',
                    'proof':{'path':proof.name,'sha256':sha(proof)}})
        dump(staging/'admission-checklist.json',checklist)
        result=evaluate(checklist,staging,'qemu-alpha',candidate)
        require([r['gate'] for r in result['blockers']]==remaining,'Unexpected admission transition')
        dump(staging/'admission-result.json',result)
        for name in ('Managed-Alpha-RC2-R2-QEMU-Installation-Recovery.txt',
                     'Managed-Alpha-RC2-R2-Installation-Recovery-Results.txt'):
            shutil.copyfile(ROOT/'docs'/name,staging/name)
        for name in ('run-rc2-install-recovery.py','run-rc2-fresh-install-boot.py','run-managed-alpha-qemu.py','publish-rc2-install-recovery.py'):
            shutil.copyfile(ROOT/'scripts'/name,staging/name)
        inventory = {p.name:sha(p) for p in sorted(staging.iterdir())}
        (staging/'SHA256SUMS').write_text(''.join(f'{v}  {k}\n' for k,v in inventory.items()))
        staging.rename(archive)
    require(all(sha(archive/k)==v for k,v in inventory.items()),'HD2 read-back failed')
    print(archive)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recovery',type=Path)
    parser.add_argument('fresh',type=Path)
    parser.add_argument('--arm64-fresh',type=Path,help='Use the verified ARM64 rescue rerun')
    args=parser.parse_args()
    publish(args.recovery,args.fresh,args.arm64_fresh)
