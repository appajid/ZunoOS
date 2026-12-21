"""Exercise an unconfirmed signed A boot and automatic return to the Android desktop on B."""
import argparse
import configparser
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

scripts=Path(__file__).resolve().parent
signed=runpy.run_path(str(scripts/'check-signed-1315-notepad.py'))
trial=runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
audit=runpy.run_path(str(scripts/'audit-1314-fresh-apps.py'))
read,require,sha,gate,retention,work=(signed[k] for k in ('read','require','sha','gate','retention','work'))
disks=signed['bulk']/'automatic-rollback'
logs=work/'automatic-rollback'


def write(p, record):
    with p.open('x') as stream:
        json.dump(record,stream,indent=2)
        stream.write('\n')


def assert_boot(out,phase,note):
    trace=(out/phase/'boot.log').read_text(errors='replace')
    first=phase=='fallback'
    order=['A','B'] if first else ['B']
    require(re.findall(r'GRUB_SELECT slot=([AB])',trace)==order,'Boot order')
    failure='HEALTH_FAILED slot=A version=1.3.15 reboot_for_bootloader_fallback=1'
    restart='reboot: Restarting system'
    require(trace.count('HEALTH_FAILED')==trace.count(restart)==int(first),'Failure count')
    markers=['GRUB_SELECT slot=A',failure,restart] if first else []
    markers+=['GRUB_SELECT slot=B','CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.14',
              'LOGIN_ACTIVE','ZUNO_GUIDED APK_ICON','ZUNO_APK_START task=launch',
              'ZUNO_ANDROID_TABLET','ZUNO_APK_LAUNCHED','reboot: Power down']
    pos=0
    for mark in markers:
        pos=trace.index(mark,pos)+len(mark)
    require(not any(s in trace for s in ('CONFIRM_MARKED slot=A','HEALTHY slot=A','Kernel panic',
           'ZUNO_APK_START task=install','INSTALL_WORKER_BEGIN','startup deadline reached',
           'did not finish starting Settings','debug-shell.service')),'Unexpected boot or app action')
    screenshot=retention['visible'](out/phase/'opened.png',note,(345,120,997,235))
    return dict(order=order,guest_reboots=int(first),opened_sha256=screenshot,note=note)


def run(arch,phase):
    directory,out=disks/arch,logs/arch
    for p in (directory,out):
        p.mkdir(parents=True,exist_ok=True)
    old=signed['logs']/arch
    staged=signed['disks']/arch/'install.qcow2'
    base=read(old/'baseline.json')
    note='maple river '+('east' if arch=='arm64' else 'west')
    require(base['note']==note and not staged.stat().st_mode & 0o222,'Existing note and frozen install')
    rescue=gate['package']/'media'/arch/'managed-alpha-rescue.img'
    if phase=='arm':
        # Branch before the first trial, never from the successful operator rollback.
        _,b=signed['candidate']['source_info'](arch)
        request=work/'Offline-Signing/signing-request.json'
        manifest=work/arch/'update-manifest.raucm'
        proof=base['proof']
        name=arch+'-update-manifest.raucm'
        require(sha(request)==signed['pin'] and sha(manifest)==proof['manifest_sha256']==read(request)['inputs'][name]
                and sha(work/'public-signatures'/(arch+'-update.cms'))==proof['cms_sha256'],'Signed inputs')
        cfg=configparser.ConfigParser()
        cfg.read(manifest)
        spec=read(gate['package']/'inventory/source-inventory.json')['architectures'][arch]
        roots=read(old/'roots.json')
        require(cfg['update']['version']=='1.3.15' and cfg['update']['compatible']==f'zunoos-managed-alpha-{arch}-update'
                and roots['A']['prefix_sha256']==cfg['image.rootfs']['sha256']
                and roots['B']==base['root'] and roots['B']['partition_sha256']==b,'Previous slot identities')
        log=(old/'install/boot.log').read_text(errors='replace')
        for key in ['HEALTHY slot=B version=1.3.14','ZUNO_UPDATE_UI SUBMITTED',
                    'ZUNO_TRUST VERIFIED manifest_sha256='+sha(manifest)+' payload_verity=1',
                    'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY','reboot: Power down']:
            require(key in log,key)
        entry,=[x for x in read(gate['package']/'release-index.json')['artifacts']
                if x['path']==f'media/{arch}/managed-alpha-rescue.img']
        require(sha(rescue)==entry['sha256'],'Signed rescue media')
        trial['arm_trial'](arch,staged,directory/'trial.qcow2',out,rescue,slot='A')
        write(out/'source.json',dict(source=str(staged),request=signed['pin'],proof=proof,
              rescue_sha256=entry['sha256'],install_log_sha256=sha(old/'install/boot.log'),
              sizes={'A':cfg.getint('image.rootfs','size'),'B':spec['root_bytes']}))
    elif phase in ('fallback','cold'):
        first=phase=='fallback'
        gate['qa']['desktop']['exercise'](arch,'notepad',phase,'trial' if first else 'fallback','reboot',
            location=(disks,logs),expected_slot='B',expected_version='1.3.14',failed_trial='1.3.15' if first else None,
            workflow=retention['app_workflow'](note),screenshot_dir=directory)
        write(out/(phase+'.json'),assert_boot(out,phase,note))
    elif phase=='records':
        require(sha(rescue)==read(out/'source.json')['rescue_sha256'],'Signed rescue readback')
        points={'seed':Path(base['source']),'staged':staged,'fallback':directory/'fallback.qcow2',
                'cold':directory/'cold.qcow2'}
        records=audit['inspect_checkpoints'](arch,'notepad',out,directory,points)
        require(records['seed']==read(old/'note-records.json')['seed'] and records['seed']['note']==note,
                'Original saved record')
        write(out/'note-records.json',records)
    else:
        path=staged if phase=='before' else directory/'cold.qcow2'
        require(not path.stat().st_mode & 0o222,'Frozen disk')
        slots={slot:signed['hash_root'](path,directory,size,slot)
               for slot,size in read(out/'source.json')['sizes'].items()}
        require(slots==read(old/'roots.json'),'Original signed root partitions')
        write(out/(phase+'.json'),slots)
    print(arch,phase,'passed',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phases',nargs='+',choices=('arm','before','fallback','cold','after','records'))
    args=parser.parse_args()
    for phase in args.phases:
        run(args.arch,phase)
