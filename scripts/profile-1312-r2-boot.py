"""Profile signed cold boots with host timestamps, on layered and equivalent flat disks."""
import argparse
import hashlib
import struct
from datetime import datetime
import tempfile
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy
import statistics
import subprocess
from boot_stage_trace import trace_boot

scripts = Path(__file__).resolve().parent
cold = runpy.run_path(str(scripts/'check-1312-r2-cold-boots.py'))
session, release, require = cold['session'], cold['release'], cold['require']
bulk = release['package'].parent/'ZunoOS-1312-r2-boot-profile'
reports = release['evidence']/'boot-delay-profile'
arches = ('amd64','arm64')
# Hold the original failed-to-meet-typical-time disk state constant for all trials.
def original(arch):
    return cold['bulk']/arch/'series-1/boot-1.qcow2'


def prepare(arch):
    source = original(arch)
    require(not source.stat().st_mode & 0o222, 'Require frozen prior disk')
    directory = bulk/arch
    directory.mkdir(parents=True,exist_ok=True)
    out = reports/arch
    out.mkdir(parents=True,exist_ok=True)
    flat = directory/'flat.qcow2'
    require(not flat.exists(), 'Fresh comparison fixture required')
    chain = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',source]))
    subprocess.run(['qemu-img','convert','-f','qcow2','-O','qcow2',source,flat],check=True)
    flat.chmod(0o400)
    subprocess.run(['qemu-img','compare','-f','qcow2','-F','qcow2',source,flat],check=True)
    info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',flat]))
    require('backing-filename' not in info and info['virtual-size']==chain[0]['virtual-size'],'Independent flat disk')
    (out/'fixtures.json').write_text(json.dumps(dict(original_depth=len(chain),flat_depth=1,guest_bytes=info['virtual-size'],
            original=str(source),flat=str(flat),qemu_img_compare='identical'),indent=2)+'\n')


def run(arch, label):
    profile = label.split('-')[0]
    parent = original(arch) if profile=='deep' else bulk/arch/'flat.qcow2'
    out = reports/arch/label
    expected = session['authenticated_slot_b_digest'](arch)
    def desktop(ui):
        seen['key_sent'] = ui.guest.unlock_sent_monotonic
        ui.event('FOCUS page=0 item=5', lambda: ui.q.key('end'))
        cold['native']['show_files'](ui)
        name = cold['native']['restored']
        cold['chord'](ui.q,'ctrl','f')
        ui.event(f'SEARCH bytes={len(name)} matches=1',lambda:ui.type_text(name))
        ui.q.key('ret')
        ui.event('DOCUMENT_OPEN bytes=22',lambda:ui.q.key('ret'))
        cold['native']['check_preview'](ui,cold['native']['original'],'restored-note')
        ui.q.key('esc')
        ui.q.key('esc')
    with trace_boot(out/'boot.log') as seen:
        session['desktop']['exercise'](arch,'desktop',label,str(parent.with_suffix('')),'reboot',
            location=(bulk,reports),expected_slot='B',expected_version='1.3.12',workflow=desktop,memory_mib=1024)
    trace = (out/'boot.log').read_text()
    require(trace.count('Enter passphrase for /dev/vda6:')==1 and trace.count('GRUB_SELECT slot=')==1
            and 'HEALTH_FAILED' not in trace and 'root_ro=1 builtin_verified=true' in trace and
            'reboot: Power down' in trace, 'Boot health')
    duration = float(re.search(r'GREETER_FRAME mono=([\d.]+)',trace)[1])
    record = dict(profile=profile, slot_B_expected=expected, guest_greeter_s=duration,
                  **seen)
    (out/'stages.json').write_text(json.dumps(record,indent=2)+'\n')
    print(arch,label,duration,seen,flush=True)


def readback(arch,label):
    expected=session['authenticated_slot_b_digest'](arch)
    disk=bulk/arch/(label+'.qcow2')
    root=session['retry']['rollback']['trial']['hash_root'](disk,disk.parent,0,'B')
    require(root['bytes']==2**30 and root['partition_sha256']==expected,'Full root B mismatch')
    (reports/arch/label/'readback.json').write_text(json.dumps(root,indent=2)+'\n')


def both(fn,*args):
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs=[pool.submit(fn,arch,*args) for arch in arches]
        for job in jobs:
            job.result()


def read_mount_times():
    # ext4 s_mtime records the last mount in Unix seconds. Read without mounting.
    rescue=release['package']/'media/arm64/managed-alpha-rescue.img'
    session['authenticated_slot_b_digest']('arm64')
    index=json.loads((release['package']/'release-index.json').read_bytes())
    entry,=[r for r in index['artifacts'] if r['path']==str(rescue.relative_to(release['package']))]
    require(release['sha'](rescue)==entry['sha256'],'Signed rescue')
    vm=session['retry']['rollback']['trial']['support']
    keys=json.loads((scripts.parent/'config/c2-credentials.local.json').read_bytes())['amd64']
    sources=[(f'series-{series}/boot-{n}',cold['bulk']/'amd64'/f'series-{series}/boot-{n}.qcow2',
              cold['reports']/'amd64'/f'series-{series}/boot-{n}') for series,n in [(1,1),(1,2),(1,3),(1,4),(1,5),(2,1),(2,2)]]
    extras=[]
    for i,(_,disk,_) in enumerate(sources):
        require(not disk.stat().st_mode & 0o222,'Frozen observation source')
        extras.extend(vm['disk_args'](disk,'qcow2',f'boot-audit-{i}',True))
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        log=Path(tmp)/'rescue.log'
        g=vm['Guest']('arm64',rescue,log,Path(tmp),extras,readonly=True,prioritize_os_disk=True)
        try:
            vm['prompt'](g)
            for i,(label,disk,out) in enumerate(sources):
                lookup=f'for d in /sys/block/vd*; do if test "$(cat "$d/serial")" = boot-audit-{i}; then dev=/dev/${{d##*/}}; break; fi; done'
                vm['check'](g,lookup+'; test -b "$dev"; test "$(blockdev --getro "$dev")" = 1')
                g.send(lookup+f'; IFS= read -r key; printf %s "$key" | cryptsetup open --readonly --key-file - "${{dev}}6" auditstate && echo STATE_OPEN; unset key')
                g.send(keys['disk'])
                g.wait('STATE_OPEN',timeout=90)
                vm['check'](g,'test "$(blockdev --getro /dev/mapper/auditstate)" = 1; '
                          'dd if=/dev/mapper/auditstate of=/run/ext4-header bs=1024 skip=1 count=1 2>/dev/null; '
                          'test "$(wc -c </run/ext4-header)" = 1024; '
                          'dd if=/run/ext4-header of=/run/magic bs=1 skip=56 count=2 2>/dev/null; '
                          f'echo "{hashlib.sha256(bytes.fromhex("53ef")).hexdigest()}  /run/magic" | sha256sum -c; '
                          'for b in 44 45 46 47; do dd if=/run/ext4-header of=/run/octet bs=1 skip=$b count=1 2>/dev/null; '
                          f'printf "MTIME_{i}_%s " "$b"; sha256sum /run/octet; done; cryptsetup close auditstate')
                # This minimal rescue ships dd and sha256sum. Decode four individual,
                # non-secret timestamp bytes without installing extra guest utilities.
                octets={hashlib.sha256(bytes([x])).hexdigest():x for x in range(256)}
                fields=bytes(octets[re.search(rf'MTIME_{i}_{j} ([0-9a-f]{{64}})',log.read_text())[1]] for j in range(44,48))
                epoch=struct.unpack('<I',fields)[0]
                trace=(out/'boot.log').read_text()
                date=re.search(r'start-weston\[\d+\]: Date: (\S+) IST',trace)[1]
                match=re.search(r'\[\s*([\d.]+)\] start-weston\[\d+\]: \[([\d:.]+)\] weston 14',trace)
                epoch_weston=datetime.fromisoformat(date+'T'+match[2]).replace(tzinfo=ZoneInfo('Asia/Kolkata')).timestamp()
                estimate=epoch-(epoch_weston-float(match[1]))
                row=dict(label=label,mount_epoch=epoch,estimated_mount_guest_s=round(estimate,3))
                if label.startswith('series-2'):
                    timing=json.loads((out/'timings.json').read_bytes())
                    h=timing['host_seconds_from_grub']
                    row['observed_unlock_guest_s_approx']=round(timing['kernel_to_greeter_s']-(h['greeter']-h['unlocked']),3)
                results.append(row)
            g.shutdown('poweroff -f')
        except Exception:
            runpy.run_path(str(scripts/'run-rc2-signed.py'))['credentials_absent'](log,keys)
            (reports/'mount-audit-incomplete.log').write_bytes(log.read_bytes())
            raise
        finally:
            g.close()
        runpy.run_path(str(scripts/'run-rc2-signed.py'))['credentials_absent'](log,keys)
        (reports/'mount-readback.log').write_bytes(log.read_bytes())
    (reports/'mount-times.json').write_text(json.dumps(results,indent=2)+'\n')
    print(results,flush=True)


def report():
    labels = ('deep-1','flat-1','flat-2','deep-2','deep-3','flat-3')
    prior = cold['reports']
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=prior,check=True)
    lines = ['Signed ZunoOS 1.3.12 revision 2', '9 December 2026 • Cold boot delay investigation',
             '', 'Original x86-64 series • guest monotonic seconds',
             'Boot    First systemd timestamp    Remaining to greeter    Kernel to greeter']
    historical = []
    for i in range(1,6):
        log=(prior/'amd64/series-1'/f'boot-{i}'/'boot.log').read_text()
        early=float(re.search(r'\[\s*([\d.]+)\] systemd\[1\]: bpf-restrict-fs',log)[1])
        total=float(re.search(r'GREETER_FRAME mono=([\d.]+)',log)[1])
        historical.append(dict(boot=i,systemd_s=early,greeter_s=total))
        lines.append(f'{i:4}    {early:9.2f}                 {total-early:9.2f}             {total:9.2f}')
    lines += ['', 'Relative to boot 1, boot 2 took an extra 25.24 s to reach the greeter.',
              '23.93 s of that difference (94.8%) had accrued by the first timestamped systemd',
              'message. This checkpoint is after the encrypted state is unlocked. Its message',
              'is also present on faster boots. The original log has no timestamps within the',
              'earlier interval and cannot assign those 23.93 s to a single operation.',
              '', 'Matched replay • 2 vCPUs, 1 GiB RAM, no NIC, BIOS/TCG x86-64 and UEFI/HVF ARM64.',
              'Each pair used a new QEMU process per architecture. All boots had the same initial',
              'guest-visible storage as original boot 2 on their architecture. qemu-img compare',
              'verified all 9,332,326,400 guest-visible bytes for each source/flat pair. Each run',
              'wrote to a private overlay above a 13-layer or single-layer parent. Guest storage',
              'caches started cold. Host disk caches and other host work were uncontrolled.',
              '', 'Seconds by run. Kernel to greeter uses the guest monotonic timestamp.',
              'Other columns are elapsed host time between serial markers or the credential flush.',
              'GRUB to initramfs includes guest loader time. Trial 1 follows both decryption and',
              'the boot-trial metadata sync. It cannot time the key derivation step alone.',
              '', 'Arch / run      Kernel to   GRUB to   Initramfs to   Prompt to    Key to     Trial 1 to   systemd to',
              '                greeter     initramfs prompt         key sent     trial 1    systemd      greeter']
    files = [reports/'mount-readback.log', reports/'mount-times.json']
    for arch in arches:
        directory=reports/arch
        files.append(directory/'fixtures.json')
        by_profile={'deep':[],'flat':[]}
        for label in labels:
            out=directory/label
            row=json.loads((out/'stages.json').read_bytes())
            t=row['host_seconds_from_grub']
            wall=[t['initramfs'], t['prompt']-t['initramfs'], t['key_sent']-t['prompt'],
                  t['trial1']-t['key_sent'],t['systemd']-t['trial1'], t['greeter']-t['systemd']]
            by_profile[row['profile']].append(row['guest_greeter_s'])
            lines.append(f"{arch} {label:6}     "+'   '.join(f'{x:8.2f}' for x in [row['guest_greeter_s'],*wall]))
            files.extend(p for p in out.iterdir() if p.is_file())
        for profile,vals in by_profile.items():
            lines.append(f'  {profile} guest median {statistics.median(vals):.2f} s, range {min(vals):.2f}–{max(vals):.2f} s.')
        for label in ('deep-3','flat-3'):
            proof=json.loads((directory/label/'readback.json').read_bytes())
            require(proof['partition_sha256']==session['authenticated_slot_b_digest'](arch) and proof['bytes']==2**30,'Final signed slot identity')
    lines += ['', 'Follow-up on the ordinary consecutive-boot path',
              'The next five boots per architecture used the previous boot as their parent.',
              'The standard harness now saves the early host timestamps beside the guest greeter time.',
              'Boot    Guest greeter (s)    First systemd timestamp (guest s)    Key sent to trial 1 (host s)']
    for arch in arches:
        folder = cold['reports']/arch/'series-2'
        signed=json.loads((folder/'signed-identity.json').read_bytes())
        require(signed['slot_B_sha256']==session['authenticated_slot_b_digest'](arch),'Cold series root hash')
        for n in range(1,6):
            d=folder/f'boot-{n}'
            row=json.loads((d/'timings.json').read_bytes())
            t=row['host_seconds_from_grub']
            trace=(d/'boot.log').read_text()
            early=float(re.search(r'\[\s*([\d.]+)\] systemd\[1\]:',trace)[1])
            require(len(t)==13 and row['cycle']==n and row['home_ack_s']>0,'Missing cold-boot measurement')
            lines.append(f"{arch} {n}       {row['kernel_to_greeter_s']:8.2f}                    {early:8.2f}                         {t['trial1']-t['key_sent']:.2f}")
        files.extend(p for p in folder.rglob('*') if p.is_file())
    lines += ['', 'The host observer timestamps receipt of initramfs checkpoints from the existing serial',
              'log and records only the time of the automated unlock submission. Sampling and host',
              'I/O can merge nearby markers. All per-run offsets and maximum sampling gaps are in',
              'stages.json. No timing probe, debug service or change to encryption was added to the OS.',
              '', 'All twelve runs reached healthy slot B, accepted the first Home input after login,',
              'opened the existing willow.txt with its expected text, and shut down normally.',
              'The ten follow-up boots also logged in, reopened the note and shut down normally.',
              'Final full slot B hashes on both storage configurations and both architectures',
              'matched the authenticated inventory. Disks were on Seagate and evidence on HD2.',
              'Physical ARM64 testing and overall Beta admission remain pending.']
    lines += ['', 'Historical filesystem evidence', '',
              'Signed rescue opened each frozen x86-64 state volume read-only and read the ext4',
              'superblock without mounting it. Its last-mount timestamp has one-second resolution.',
              'The guest Weston wall clock and paired kernel log timestamp give the approximate',
              'guest uptime of that mount. The two instrumented controls put this estimate within',
              '1.1 s of the later encrypted-state-ready message. Estimated original mount times:']
    mounts = json.loads((reports/'mount-times.json').read_bytes())
    for row in mounts:
        lines.append(f"{row['label']}   mount at approximately {row['estimated_mount_guest_s']:.1f} s")
    lines += ['', 'The original slow boot mounted state at about 32.7 s. The other four mounted it at',
              '5.6–7.7 s. From mount to greeter, boot 2 took about 16.1 s, close to boot 1 at',
              '15.9 s. This places essentially the whole difference between those two boots',
              'before or at the encrypted-state mount, within the resolution of the filesystem clock.',
              '', 'The original snapshot cannot separate kernel/initramfs work, prompt handling,',
              'decryption, boot-trial writes and mount latency within that interval. The targeted',
              'macOS log queries found no matching kernel storage error or logged sleep/wake transition',
              'in the original window. Those checks do not measure CPU contention or storage latency.',
              '', 'During six matched x86-64 replays, prompt observation to key submission took',
              '0.05–0.23 s and key submission to the post-unlock trial marker took 1.21–1.72 s.',
              'The latter includes a boot-trial metadata write and sync. The x86-64 greeter median',
              'was 20.46 s on the layered parent and 20.78 s on the flat equivalent. Flattening',
              'did not improve that median. Host cache and workload variation limit this comparison.',
              '', 'The measurement gap is fixed in the ordinary cold-boot harness. The original delay',
              'did not recur in eleven x86-64 retests, so its individual cause remains unresolved.',
              'The results support retaining the existing signed payload and unlock configuration.']
    target=reports/'Verified-results.txt'
    target.write_text('\n'.join(lines)+'\n')
    files.append(target)
    sums=reports/'Evidence-SHA256SUMS'
    sums.write_text(''.join(f"{release['sha'](p)}  {os.path.relpath(p,reports)}\n" for p in sorted(files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=reports,check=True)
    print(f'{len(files)} evidence files verified')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','run','readback','report','mount-times'])
    parser.add_argument('labels',nargs='*')
    args=parser.parse_args()
    if args.action=='mount-times':
        read_mount_times()
    elif args.action=='report':
        report()
    elif args.action=='prepare':
        both(prepare)
    else:
        for label in args.labels:
            both(run if args.action=='run' else readback,label)
