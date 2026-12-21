"""Exercise an unconfirmed signed B boot and automatic return to the Android desktop on A."""
import argparse
import configparser
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

scripts=Path(__file__).resolve().parent
signed=runpy.run_path(str(scripts/'check-signed-1316-notepad.py'))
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
    order=['B','A'] if first else ['A']
    require(re.findall(r'GRUB_SELECT slot=([AB])',trace)==order,'Boot order')
    failure='HEALTH_FAILED slot=B version=1.3.16 reboot_for_bootloader_fallback=1'
    restart='reboot: Restarting system'
    require(trace.count('HEALTH_FAILED')==trace.count(restart)==int(first),'Failure count')
    markers=['GRUB_SELECT slot=B',failure,restart] if first else []
    markers+=['GRUB_SELECT slot=A','CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.15',
              'LOGIN_ACTIVE','ZUNO_GUIDED APK_ICON','ZUNO_APK_START task=launch',
              'ZUNO_ANDROID_TABLET','ZUNO_APK_LAUNCHED','reboot: Power down']
    pos=0
    for mark in markers:
        pos=trace.index(mark,pos)+len(mark)
    require(not any(s in trace for s in ('CONFIRM_MARKED slot=B','HEALTHY slot=B','Kernel panic','Oops:',
           'ZUNO_APK_START task=install','INSTALL_WORKER_BEGIN','startup deadline reached',
           'did not finish starting Settings','debug-shell.service')),'Unexpected boot or app action')
    screenshot=retention['visible'](out/phase/'opened.png',note,(345,120,997,235))
    return dict(order=order,guest_reboots=int(first),opened_sha256=screenshot,note=note)


def run(arch,phase):
    require(disks.parent.resolve(strict=True)==Path('/Volumes/Seagate/ZunoOS-android-installer-1316-r1') and
            work.resolve(strict=True)==Path('/Volumes/Macintosh HD2/ZunoOS/build/android-installer-1316-r1'),'Volumes')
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
        require(sha(old.parent/'Evidence-SHA256SUMS')=='ea56dbd82f3f3e4c0cac30da435a37f07aad7eedd31849d4b8ae02a54afa4830','Prior signed evidence')
        subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=old.parent,check=True)
        _,a=signed['candidate']['source_info'](arch)
        request=work/'Offline-Signing/signing-request.json'
        manifest=work/arch/'update-manifest.raucm'
        proof=signed['check_proof'](arch)
        name=arch+'-update-manifest.raucm'
        require(sha(request)==signed['pin'] and sha(manifest)==proof['manifest_sha256']==read(request)['inputs'][name]
                and sha(work/'public-signatures'/(arch+'-update.cms'))==proof['cms_sha256'],'Signed inputs')
        cfg=configparser.ConfigParser()
        cfg.read(manifest)
        spec=signed['config'](signed['prior']['work']/arch/'update-manifest.raucm')
        roots=read(old/'roots.json')
        require(cfg['update']['version']=='1.3.16' and cfg['update']['compatible']==f'zunoos-managed-alpha-{arch}-update'
                and roots['B']['prefix_sha256']==cfg['image.rootfs']['sha256']
                and roots['A']==base['root'] and roots['A']['partition_sha256']==a,'Previous slot identities')
        log=(old/'install/boot.log').read_text(errors='replace')
        for key in ['HEALTHY slot=A version=1.3.15','ZUNO_UPDATE_UI SUBMITTED',
                    'ZUNO_TRUST VERIFIED manifest_sha256='+sha(manifest)+' payload_verity=1',
                    'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY','reboot: Power down']:
            require(key in log,key)
        entry,=[x for x in read(gate['package']/'release-index.json')['artifacts']
                if x['path']==f'media/{arch}/managed-alpha-rescue.img']
        require(sha(rescue)==entry['sha256'],'Signed rescue media')
        trial['arm_trial'](arch,staged,directory/'trial.qcow2',out,rescue,slot='B')
        write(out/'source.json',dict(source=str(staged),request=signed['pin'],proof=proof,
              rescue_sha256=entry['sha256'],install_log_sha256=sha(old/'install/boot.log'),
              sizes={'B':cfg.getint('image.rootfs','size'),'A':spec.getint('image.rootfs','size')}))
    elif phase in ('fallback','cold'):
        first=phase=='fallback'
        gate['qa']['desktop']['exercise'](arch,'notepad',phase,'trial' if first else 'fallback','reboot',
            location=(disks,logs),expected_slot='A',expected_version='1.3.15',failed_trial='1.3.16' if first else None,
            workflow=signed['app_workflow'](note),screenshot_dir=directory)
        write(out/(phase+'.json'),assert_boot(out,phase,note))
    elif phase=='records':
        require(sha(rescue)==read(out/'source.json')['rescue_sha256'],'Signed rescue readback')
        points={'seed':signed['disks']/arch/'baseline.qcow2','staged':staged,'fallback':directory/'fallback.qcow2',
                'cold':directory/'cold.qcow2'}
        records=audit['inspect_checkpoints'](arch,'notepad',out,directory,points)
        require(set(records)==set(points) and all(v==read(old/'note-records.json')['seed'] for v in records.values()) and records['seed']['note']==note,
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
