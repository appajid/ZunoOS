"""Retry the owner-signed Android update from the post-fallback A checkpoint."""
import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

scripts = Path(__file__).resolve().parent
rollback = runpy.run_path(str(scripts/'check-1316-automatic-rollback.py'))
signed, gate, retention, work, sha, read, require, write = (
    rollback[k] for k in ('signed','gate','retention','work','sha','read','require','write'))
vm = retention['support']
disks = signed['bulk']/'recovered-picker-retry'
logs = work/'recovered-picker-retry'
recovery = rollback['logs']
pin = '2f78de16cfcd3ced85deb10e25317021f9cd7961920653650c9567a274ec37f3'


def check_parent(child, parent):
    meta = json.loads(subprocess.check_output(['qemu-img','info','--output=json',child]))
    require(Path(meta['full-backing-filename']).resolve()==parent.resolve() and
            not (child.stat().st_mode | parent.stat().st_mode) & 0o222, 'Frozen disk chain')


def check_inputs(arch):
    require(disks.parent.resolve(strict=True)==Path('/Volumes/Seagate/ZunoOS-android-installer-1316-r1') and
            work.resolve(strict=True)==Path('/Volumes/Macintosh HD2/ZunoOS/build/android-installer-1316-r1'),'Storage')
    runpy.run_path(str(scripts/'report-1316-automatic-rollback.py'))['verify_cms'](arch)
    require(sha(recovery/'Evidence-SHA256SUMS')==pin, 'Previous evidence pin')
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=recovery,check=True)
    old = recovery/arch
    source = read(old/'source.json')
    staged = signed['disks']/arch/'install.qcow2'
    require(Path(source['source'])==staged,'Signed installation')
    parent = staged
    for name in ('trial','fallback','cold'):
        child = rollback['disks']/arch/(name+'.qcow2')
        check_parent(child,parent)
        parent = child
    note = read(old/'note-records.json')['cold']['note']
    for phase in ('fallback','cold'):
        require(rollback['assert_boot'](old,phase,note)==read(old/(phase+'.json')), 'Automatic rollback')
    request = work/'Offline-Signing/signing-request.json'
    proof = source['proof']
    manifest = work/arch/'update-manifest.raucm'
    cfg = configparser.ConfigParser()
    cfg.read(manifest)
    require(sha(request)==signed['pin']==source['request'] and
            sha(manifest)==read(request)['inputs'][arch+'-update-manifest.raucm']==proof['manifest_sha256'] and
            cfg['update']['version']=='1.3.16' and cfg['update']['compatible']==f'zunoos-managed-alpha-{arch}-update' and
            sha(work/'public-signatures'/(arch+'-update.cms'))==proof['cms_sha256'] and
            sha(work/arch/'media/managed-alpha.raucb')==proof['bundle_sha256'],'Signed update identity')
    _, a_hash = signed['candidate']['source_info'](arch)
    require(read(old/'after.json')['A']['partition_sha256']==a_hash,'Recovered A identity')
    rescue = gate['package']/'media'/arch/'managed-alpha-rescue.img'
    entry, = [item for item in read(gate['package']/'release-index.json')['artifacts']
              if item['path']==f'media/{arch}/managed-alpha-rescue.img']
    require(sha(rescue)==entry['sha256']==source['rescue_sha256'],'Signed rescue pin')
    return parent,staged,rescue


def prepare(arch):
    parent,staged,rescue = check_inputs(arch)
    out,folder = logs/arch,disks/arch
    folder.mkdir(parents=True)
    out.mkdir(parents=True)
    child = folder/'recovered.qcow2'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,child],check=True)
    # Read only the pre-fault grub.cfg from the staged ancestor. Never copy its boot counters.
    dev = vm['disk_args'](child,'qcow2','retry-child')+vm['disk_args'](staged,'qcow2','reference',True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        guest = vm['Guest'](arch,rescue,out/'prepare.log',Path(tmp),dev,readonly=True,
                            image_format='raw',prioritize_os_disk=True)
        try:
            vm['prompt'](guest)
            vm['check'](guest, r'''test "$(cat /sys/block/vdb/serial)" = retry-child
test "$(cat /sys/block/vdc/serial)" = reference
test "$(blockdev --getro /dev/vdc)" = 1
dst=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdb*)
ref=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdc*)
test -b "$dst"
test -b "$ref"
mkdir /run/recovered /run/reference
mount -o ro "$ref" /run/reference
mount "$dst" /run/recovered
cd /run/recovered/grub
cp grubenv /run/original-env
grub-editenv grubenv list
test "$(grep -c 'set test_fault=systemd.mask=zuno-session.service' grub.cfg)" = 1
sed '/^  set test_fault=systemd.mask=zuno-session[.]service$/d;s/ [$]test_fault ro rootfstype=/ ro rootfstype=/' grub.cfg >/run/clean.cfg
cmp /run/clean.cfg /run/reference/grub/grub.cfg
test "$(grep -c 'test_fault' /run/clean.cfg)" = 0
cp /run/clean.cfg grub.cfg
sync
cmp grub.cfg /run/reference/grub/grub.cfg
cmp grubenv /run/original-env
sha256sum grub.cfg grubenv
cd /
umount /run/recovered
umount /run/reference
echo RETRY_CONFIG_RESTORED_GRUBENV_UNCHANGED'''.replace('\n','; '))
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
    child.chmod(0o400)
    check_parent(child,parent)
    write(out/'parent.json',dict(recovered=str(parent),reference=str(staged),recovery_pin=pin))
    print(arch,'recovered copy prepared',flush=True)


def check_trace(arch, phase):
    out = logs/arch/phase
    src = read(recovery/arch/'source.json')
    retry = phase=='picker'
    version,slot = ('1.3.15','A') if retry else ('1.3.16','B')
    text = (out/'boot.log').read_text(errors='replace')
    require(re.findall(r'GRUB_SELECT slot=([AB])',text)==[slot],'Single selected slot')
    require(not any(x in text for x in ('HEALTH_FAILED','Kernel panic','Oops:','debug-shell.service','systemd.debug_shell=',
            'systemd.mask=zuno-session.service','reboot: Restarting system','ZUNO_APK_START task=install',
            'startup deadline reached','did not finish starting Settings')), 'Unexpected fault or reinstall')
    tokens = ['GRUB_SELECT slot='+slot,'CONFIRM_MARKED slot='+slot,
              f'HEALTHY slot={slot} version={version}', 'LOGIN_ACTIVE']
    require(text.count('INSTALL_WORKER_BEGIN')==text.count('ZUNO_UPDATE_UI SUBMITTED')==int(retry),'Picker submission count')
    if retry:
        tokens += ['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
                   'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha.raucb',
                   'ZUNO_TRUST VERIFIED manifest_sha256='+src['proof']['manifest_sha256']+' payload_verity=1',
                   'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY']
    else:
        tokens += ['ZUNO_GUIDED APK_ICON','ZUNO_APK_START task=launch','ZUNO_ANDROID_TABLET','ZUNO_APK_LAUNCHED']
        note = read(recovery/arch/'note-records.json')['cold']['note']
        retention['visible'](out/'opened.png',note,(345,120,997,235))
    offset=0
    for marker in tokens+['reboot: Power down']:
        offset = text.index(marker,offset)+len(marker)


def exercise(arch,phase):
    out,folder=logs/arch,disks/arch
    parent={'picker':'recovered','updated':'picker','cold':'updated'}[phase]
    retry = phase=='picker'
    src = read(recovery/arch/'source.json')
    note = read(recovery/arch/'note-records.json')['cold']['note']
    require(read(out/'parent.json')['recovery_pin']==pin,'Prepared descendant')
    def workflow(ui):
        if retry:
            signed['picker']['identity'](ui,'1.3.15','A')
            signed['picker']['install_from_picker'](ui,src['proof'])
        else:
            signed['app_workflow'](note)(ui)
    gate['qa']['desktop']['exercise'](arch,'desktop' if retry else 'notepad',phase,parent,'reboot',
        location=(disks,logs),expected_slot='A' if retry else 'B',expected_version='1.3.15' if retry else '1.3.16',
        workflow=workflow,screenshot_dir=folder,
        update_folder=(work/arch/'media').resolve(strict=True) if retry else None)
    check_parent(folder/(phase+'.qcow2'),folder/(parent+'.qcow2'))
    check_trace(arch,phase)
    print(arch,phase,'passed',flush=True)


def verify_data(arch):
    out,folder=logs/arch,disks/arch
    src=read(recovery/arch/'source.json')
    require(sha(gate['package']/'media'/arch/'managed-alpha-rescue.img')==src['rescue_sha256'],'Signed rescue')
    points={'seed':rollback['disks']/arch/'cold.qcow2','staged':folder/'picker.qcow2',
            'updated':folder/'updated.qcow2','cold':folder/'cold.qcow2'}
    records=rollback['audit']['inspect_checkpoints'](arch,'notepad',out,folder,points)
    prior=read(recovery/arch/'note-records.json')['cold']
    require(set(records)==set(points) and all(r==prior for r in records.values()),'Saved database record continuity')
    write(out/'note-records.json',records)
    print(arch,'database audit passed',flush=True)


def verify_roots(arch):
    out,folder=logs/arch,disks/arch
    src=read(recovery/arch/'source.json')
    disk=folder/'cold.qcow2'
    require(not disk.stat().st_mode & 0o222,'Frozen final disk')
    roots={slot:signed['hash_root'](disk,folder,size,slot) for slot,size in src['sizes'].items()}
    cfg=configparser.ConfigParser()
    cfg.read(work/arch/'update-manifest.raucm')
    require(roots['B']['prefix_sha256']==cfg['image.rootfs']['sha256'] and
            roots['A']==read(recovery/arch/'after.json')['A'],'Signed B root and preserved A')
    write(out/'roots.json',roots)
    print(arch,'root hashes passed',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phases',nargs='+',choices=('prepare','picker','updated','cold','data','roots'))
    args=parser.parse_args()
    for phase in args.phases:
        if phase=='prepare':
            prepare(args.arch)
        elif phase=='data':
            verify_data(args.arch)
        elif phase=='roots':
            verify_roots(args.arch)
        else:
            exercise(args.arch,phase)
