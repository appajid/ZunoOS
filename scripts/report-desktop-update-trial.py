"""Validate the accepted build logs, UI sessions, release identity and partition readbacks."""
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import re
import runpy

cfg=runpy.run_path(str(Path(__file__).with_name('build-desktop-update-trial.py')))
bulk,report=cfg['bulk'],cfg['report']
def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def require(ok, detail):
    if not ok: raise ValueError(detail)
def read(path): return json.loads(path.read_bytes())


def summarize(attempt,test_id):
    verified=read(report/'package-verification.json')
    require(verified=={'candidate':'managed-alpha-1-3-11-qemu-storage-r1','verified_artifacts':9},'release check')
    inputs=read(report.parent/'fresh-recovery-1311-r1/Verified-inputs.json')['architectures']
    data={}
    files=[report/'package-verification.json',report/'Tester-guide.txt']
    for arch in ('amd64','arm64'):
        base=report/arch/attempt
        out=base/test_id/arch
        build=(base/'build.log').read_text(errors='replace')
        require('8 passed; 0 failed' in build and 'DESKTOP_TRIAL_WRITTEN' in build and 'reboot: Power down' in build,arch)
        trial=bulk/arch/attempt/'root/trial.squashfs'
        require(digest(trial)+'  /out/trial.squashfs' in build,'trial root readback')
        size=lambda flag:sum(map(int,re.findall(r'^'+flag+r' \S+ (\d+)\s*$',build,re.M)))
        readback=read(out/'slot-readback.json')
        require(readback['initial']==readback['refuse'] and readback['initial']['bytes']==1024**3,'refusal changed B')
        manifest=report.parent/'fresh-retention-ab-r1'/arch/'update-manifest.raucm'
        require(digest(manifest)==inputs[arch]['manifest_sha256'],'manifest')
        ini=configparser.ConfigParser();ini.read(manifest)
        require(readback['accept']['prefix_sha256']==ini['image.rootfs']['sha256'],'installed bytes')
        for phase in ('absent','refuse','accept','boot'):
            logs=out/phase
            log=(logs/'boot.log').read_text(errors='replace')
            version,slot=('1.3.11','B') if phase=='boot' else ('1.3.10','A')
            for marker in [f'version={version} slot={slot}','LOGIN_ACTIVE','reboot: Power down']:
                require(marker in log,f'{arch}/{phase}: {marker}')
            require('debug-shell.service' not in log,f'{arch} debug console')
            if phase=='absent':
                require('STAGE_BEGIN' not in log and 'attach the qemu update folder' in (logs/'folder-missing.txt').read_text().lower(),'missing folder')
            if phase=='refuse':
                require(log.count('ZUNO_UPDATE_UI FILES count=2')==2 and log.count('STAGE_BEGIN active=A')==1,'cancel')
                require('TRUST_REFUSED inactive_slot_untouched=1' in log and 'ZUNO_UPDATE_UI REFUSED' in log,'refusal')
            if phase=='accept':
                for marker in ('STAGE_BEGIN active=A bundle=managed-alpha-update.raucb',
                               'ZUNO_TRUST VERIFIED manifest_sha256='+inputs[arch]['manifest_sha256']+' payload_verity=1',
                               'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY'):
                    require(marker in log,marker)
            if phase=='boot':
                require('1.3.11 | slot B' in (logs/'system.txt').read_text(),'visible updated version')
            require((bulk/arch/attempt/test_id/arch/(phase+'.qcow2')).stat().st_mode & 0o222 == 0,'unfinished VM')
            files.extend(sorted(logs.glob('*')))
        files.extend([base/'build.log',out/'slot-readback.json'])
        data[arch]=dict(engineering_slot_A_sha256=digest(trial),added_installed_file_bytes=size('AFTER')-size('BEFORE'),
                        signed_bundle_sha256=inputs[arch]['bundle_sha256'],slot_B_sha256_after_refusal=readback['refuse']['partition_sha256'],
                        signed_installed_root_sha256=readback['accept']['prefix_sha256'],graphical_login='1.3.11 slot B')
    summary=report/'Verified-results.json'
    summary.write_text(json.dumps(dict(host_check=verified,architectures=data,physical_arm64='pending'),indent=2)+'\n')
    files.extend([summary,report/'Verified-results.txt'])
    (report/'SHA256SUMS').write_text(''.join(f'{digest(p)}  {p.relative_to(report)}\n' for p in files if p.is_file()))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('attempt');p.add_argument('test_id')
    summarize(**vars(p.parse_args()))
