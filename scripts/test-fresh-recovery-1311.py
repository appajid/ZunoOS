"""Interrupt a signed write, retry it, and exercise autonomous B-to-A recovery."""
import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

scripts=Path(__file__).resolve().parent
old=runpy.run_path(str(scripts/'test-fresh-retention-ab.py'))
signed=old['reports']
report=signed.parent/'fresh-recovery-1311-r1'
bulk=Path('/Volumes/Seagate/ZunoOS-fresh-recovery-1311-r1')
read=old['read']
check=old['support']['check']
sha=old['support']['sha']
receipt='/state/rauc/update-receipt'


def sample(path,index):
    with path.open('rb') as f:
        f.seek(index*4096)
        block=f.read(4096)
        if len(block)!=4096:
            raise ValueError('Missing signed sample')
        return hashlib.sha256(block).hexdigest()


def checked(command,expected):
    return f'{command} | sha256sum | grep -F {expected}'


def run(arch,app,phase,attempt):
    os.umask(0o077)
    out=report/arch
    disks=bulk/arch
    out.mkdir(exist_ok=True,parents=True)
    disks.mkdir(exist_ok=True,parents=True)
    stem=f'{app}-{attempt}'
    parent=app+('-keep-2' if app=='7zip' else '-keep-1')
    fixtures=read(signed/'starting-disks.json')
    case=fixtures['cases'][arch+'/'+parent]
    source=Path(case['source_chain'][0])
    if any(Path(p).stat().st_mode & 0o222 for p in case['source_chain']):
        raise ValueError('Expected frozen Keep data')
    proof=read(signed/'signed-bundle-verification.json')['architectures'][arch]
    keys=read(scripts.parent/'config/c2-credentials.local.json')[arch]
    baseline=signed.parent/'a4-uninstall-ab-r1'/arch/'root.squashfs'
    target=signed/arch/'root.squashfs'
    m=configparser.ConfigParser()
    m.read(signed/arch/'update-manifest.raucm')
    root_b=m['image.rootfs']['sha256']
    root_a=case['root_sha256']
    if phase=='cut':
        if sha(target)!=root_b or sha(baseline)!=root_a or sha(source)!=fixtures['container_sha256'][str(source)]:
            raise ValueError('Unexpected starting disk or signed root')
    # These existing blocks naturally differ, so the test needs no marker writes to either slot.
    late={'amd64':103163,'arm64':100358}[arch]
    if not all(sample(target,i)!=sample(baseline,i) for i in (0,late)):
        raise ValueError('Samples do not distinguish the two roots')
    partial='; '.join(checked(f'dd if=/dev/vda5 bs=4096 skip={i} count=1 status=none',sample(p,i))
                      for i,p in [(0,target),(late,baseline)])
    a_check=checked(f'head -c {baseline.stat().st_size} /dev/vda4',root_a)
    b_before=checked(f'head -c {baseline.stat().st_size} /dev/vda5',root_a)
    cutdisk=disks/(stem+'-cut.qcow2')
    retrydisk=disks/(stem+'-retry.qcow2')
    cut_dir=out/(stem+'-cut')
    retry_dir=out/(stem+'-retry')

    def interrupt(g):
        check(g,a_check+'; '+b_before,600)
        g.send('/usr/lib/zunoos/zuno-update stage managed-alpha.raucb >/run/test-stage-output 2>&1 &')
        g.wait('ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',timeout=600)
        g.wait('50% Copying image to rootfs.1',timeout=900)
        check(g,'pid=$(systemctl show -p MainPID --value rauc.service); test "$pid" -gt 1; '
              'kill -STOP "$pid"; sync; '+partial+'; cat '+receipt+
              '; grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"; echo PARTIAL_B_VERIFIED',150)
        g.process.kill()
        if g.process.wait(timeout=30)!=-9:
            raise ValueError('Unexpected power-cut simulation result')
        data=g.log.read_bytes()
        if b'INSTALL_WORKER_COMPLETE' in data or b'Copying image to rootfs.1 done.' in data:
            raise ValueError('Cut missed the write window')

    if phase=='cut':
        old['control'](arch,source,cutdisk,cut_dir,'A',proof,keys,interrupt=interrupt)
        print(arch,app,'mid-write interruption verified',flush=True)
        return
    trace=(cut_dir/'control.log').read_text(errors='replace')
    past=re.findall(r'(?m)^([0-9a-f]{32}) A pending\s*$',trace)
    if len(past)!=1 or 'PARTIAL_B_VERIFIED' not in trace or cutdisk.stat().st_mode & 0o222:
        raise ValueError('Missing verified interrupted disk')
    job=past[0]

    def before_retry(g):
        check(g,a_check+'; '+partial+f'; grep -Fx "{job} A pending" {receipt}; '
              'rc=0; /usr/lib/zunoos/zuno-update stage-status >/run/recovery-status 2>&1 || rc=$?; '
              'cat /run/recovery-status; test "$rc" = 1; grep -F "STAGE_INTERRUPTED reboot_allowed=0" /run/recovery-status; '
              'grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"; echo SAFE_RECOVERY_A',600)

    def arm_failure(g):
        check(g,f'cat {receipt}; grep -Eq "^[0-9a-f]{{32}} A ready$" {receipt}; '
              f'test "$(cut -d" " -f1 {receipt})" != {job}; '
              'cd /boot-state/grub; grep -Eq "^ *set rootpart=5$" grub.cfg; '
              'test "$(grep -c " ro rootfstype=" grub.cfg)" = 1; '
              'grub-editenv grubenv list >/run/pre-fault-order; grep -Fx "B_TRY=0" /run/pre-fault-order; '
              'grep -Fx "B_OK=1" /run/pre-fault-order; '
              r"""sed -i 's/set rootpart=5/set rootpart=5\n  set test_fault=systemd.mask=zuno-session.service/;s/ ro rootfstype=/ $test_fault ro rootfstype=/' grub.cfg; """
              'test "$(grep -c systemd.mask=zuno-session.service grub.cfg)" = 1; '
              'grub-editenv grubenv list | cmp - /run/pre-fault-order; sync; echo B_SESSION_FAULT_ARMED')

    if phase=='retry':
        old['control'](arch,cutdisk,retrydisk,retry_dir,'A',proof,keys,before_retry=before_retry,after_stage=arm_failure)
        print(arch,app,'authenticated retry and inactive root readback verified',flush=True)
        return
    if 'B_SESSION_FAULT_ARMED' not in (retry_dir/'control.log').read_text(errors='replace'):
        raise ValueError('Missing verified retry')
    label=stem+'-fallback'
    dest=out/label
    note=case['saved_item'].get('note')
    old['qa']['desktop']['exercise'](arch,app,label,stem+'-retry','reboot',location=(bulk,report),
                                    workflow=old['app_workflow'](note),failed_trial='1.3.11')
    trace=(dest/'boot.log').read_bytes()
    if (trace.count(b'GRUB_SELECT slot=')!=2 or trace.count(b'M12_ENCRYPTED_STATE_UNLOCKED')!=2 or
        b'HEALTHY slot=B' in trace or b'CONFIRM_MARKED slot=B' in trace or b'CONFIRM_MARKED slot=A' not in trace):
        raise ValueError('Invalid boot sequence')
    disk=disks/(label+'.qcow2')
    record=dict(arch=arch,app=app,phase='keep',slot='A',version='1.3.10',note=note,disk=str(disk))
    (dest/'verified.json').write_text(json.dumps(record,indent=2)+'\n')
    old['read_only_audit'](arch,label,location=(bulk,report))
    audit=read(dest/'data-audit.json')
    if any(audit[k]!=v for k,v in case['saved_item'].items() if k not in ('observer','log_file','log_sha256')):
        raise ValueError('Recovered data mismatch')
    for path in [disk,retrydisk,cutdisk]:
        subprocess.run(['qemu-img','check','-q',path],check=True)
    (dest/'recovery-result.json').write_text(json.dumps(dict(**record,partial_B_blocks=[0,late],
        aborted_request=job,manifest_sha256=proof['manifest_sha256'],baseline_sha256=root_a,
        target_sha256=root_b,gui_sha256=sha(dest/'opened.png'),data_audit=audit),indent=2)+'\n')
    print(arch,app,'automatic fallback and retained app data verified',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('app',choices=['7zip','notepad'])
    p.add_argument('phase',choices=['all','cut','retry','fallback'])
    p.add_argument('attempt',type=int)
    a=p.parse_args()
    for phase in (['cut','retry','fallback'] if a.phase=='all' else [a.phase]):
        run(a.arch,a.app,phase,a.attempt)
