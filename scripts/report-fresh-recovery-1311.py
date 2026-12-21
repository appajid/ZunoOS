"""Verify the surviving slot contents and the evidence for the 1.3.11 recovery drill."""
import argparse
import json
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

scripts=Path(__file__).resolve().parent
lab=runpy.run_path(str(scripts/'test-fresh-recovery-1311.py'))
root=lab['report']
sha=lab['sha']
read=lab['read']
support=lab['old']['support']


def require(ok, detail):
    if not ok:
        raise ValueError(str(detail))


def inspect(arch, disk, out, a, b):
    proof=read(support['reports']/'arm64-stage-r2/receipt.json')
    inspector=Path(proof['media'])
    require(sha(inspector)==proof['media_sha256'],inspector)
    with tempfile.TemporaryDirectory(dir=lab['bulk']/arch) as t:
        extra=support['disk_args'](disk,'qcow2','readback',True)
        g=support['Guest']('arm64',inspector,out/'slot-readback.log',Path(t),extra,
                           readonly=True,image_format='qcow2',prioritize_os_disk=True)
        try:
            support['prompt'](g)
            cmd='test "$(cat /sys/block/vdb/serial)" = readback; test "$(blockdev --getro /dev/vdb)" = 1; '
            for part,payload in [(4,a),(5,b)]:
                cmd+=lab['checked'](f'head -c {payload.stat().st_size} /dev/vdb{part}',sha(payload))+'; '
            cmd+=('part=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdb*); mkdir /run/bootstate; '
                  'mount -o ro "$part" /run/bootstate; cd /run/bootstate/grub; '
                  'for flag in A_OK=1 A_TRY=0 B_TRY=1; do grep -aFx "$flag" grubenv; done; '
                  'cd /; umount /run/bootstate; echo FINAL_READBACK_PASS')
            support['check'](g,cmd,650)
            g.shutdown('poweroff -f')
        finally:
            g.close()


def report(attempts):
    inputs=read(root/'Verified-inputs.json')
    fixtures=read(lab['signed']/'starting-disks.json')
    files={root/'Verified-inputs.json'}
    records=[]
    for (arch,app),n in zip([('amd64','7zip'),('amd64','notepad'),('arm64','notepad')],attempts,strict=True):
        stem=f'{app}-{n}'
        out=root/arch/(stem+'-fallback')
        rec=read(out/'recovery-result.json')
        disk=Path(rec['disk'])
        request=rec['aborted_request']
        proof=inputs['architectures'][arch]
        require(proof['manifest_sha256']==rec['manifest_sha256'],out)
        check_dir=root/arch/(stem+'-cut')
        retry_dir=root/arch/(stem+'-retry')
        cut=(check_dir/'control.log').read_bytes()
        retry=(retry_dir/'control.log').read_bytes()
        ordinary=(out/'boot.log').read_bytes()
        def ordered(data,markers):
            start=0
            for s in markers:
                offset=data.find(s.encode(),start)
                require(offset>=0,(out,s))
                start=offset+len(s)
        ordered(cut,['GRUB_SELECT slot=A','GRUB_ORIGINAL_RESTORED',proof['manifest_sha256'],'50% Copying image to rootfs.1',
                     request+' A pending','ORDER=A B','PARTIAL_B_VERIFIED'])
        ordered(retry,['GRUB_SELECT slot=A','HEALTHY slot=A version=1.3.10',request+' A pending',
                       'STAGE_INTERRUPTED reboot_allowed=0','SAFE_RECOVERY_A',proof['manifest_sha256'],
                       'INSTALL_WORKER_COMPLETE verified_exit=0',rec['target_sha256'],'ORDER=B A','B_SESSION_FAULT_ARMED'])
        require(b'INSTALL_WORKER_COMPLETE' not in cut and b'GRUB_SELECT slot=B' not in retry,retry_dir)
        newids=re.findall(rb'(?m)^([0-9a-f]{32}) A ready\s*$',retry)
        require(len(newids)==1 and newids[0].decode()!=request,retry_dir)
        ordered(ordinary,['GRUB_SELECT slot=B','M12_ENCRYPTED_STATE_UNLOCKED',
                          'HEALTH_FAILED slot=B version=1.3.11 reboot_for_bootloader_fallback=1','reboot: Restarting system',
                          'GRUB_SELECT slot=A','M12_ENCRYPTED_STATE_UNLOCKED','CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.10',
                          'LOGIN_ACTIVE','ZUNO_GUIDED APK_ICON' if app=='notepad' else 'ZUNO_GUIDED ICON',
                          'ZUNO_ANDROID_TABLET' if app=='notepad' else 'ZUNO_WINDOWS LAUNCH','reboot: Power down'])
        require(b'debug-shell.service' not in ordinary and b'HEALTHY slot=B' not in ordinary,out)
        require(rec['gui_sha256']==sha(out/'opened.png') and rec['data_audit']['log_sha256']==sha(out/'data-audit.log'),out)
        case=fixtures['cases'][arch+'/'+app+('-keep-2' if app=='7zip' else '-keep-1')]
        chain=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',disk]))
        names=[Path(entry['filename']).resolve() for entry in chain]
        want=[disk,disk.parent/(stem+'-retry.qcow2'),disk.parent/(stem+'-cut.qcow2')]+list(map(Path,case['source_chain']))
        require(names==want and all(p.stat().st_mode & 0o222==0 for p in names),names)
        a=lab['signed'].parent/'a4-uninstall-ab-r1'/arch/'root.squashfs'
        b=lab['signed']/arch/'root.squashfs'
        require(sha(a)==rec['baseline_sha256'] and sha(b)==rec['target_sha256'],out)
        if not (out/'slot-readback.log').exists():
            inspect(arch,disk,out,a,b)
        ordered((out/'slot-readback.log').read_bytes(),[sha(a),sha(b),'A_OK=1','A_TRY=0','B_TRY=1','FINAL_READBACK_PASS','reboot: Power down'])
        files.update(p for folder in (check_dir,retry_dir,out) for p in folder.iterdir() if p.is_file())
        records.append(dict(architecture=arch,application=app,restored_slot='A',restored_version='1.3.10',
                            interruption_request=request,retry_request=newids[0].decode(),
                            saved_item=rec['note'] or rec['data_audit']['zip_sha256'],evidence=str(out.relative_to(root))))
    summary=root/'Recovery-results.json'
    summary.write_text(json.dumps(dict(cases=records,physical_arm64='pending'),indent=2)+'\n')
    files.add(summary)
    report_file=root/'Recovery-results.txt'
    report_file.write_text("""ZunoOS Managed Alpha 1.3.11 | Interrupted update and automatic rollback
6 December 2026 | Desktop-profile QEMU installations

All three installations recovered from an interrupted write to B. Each
then completed a signed retry, rejected a failed B boot, and returned to the
working 1.3.10 desktop on A automatically.

App and architecture       Reopened on A                         Independent data check
7-Zip on x86-64            maple.zip                             Archive and member matched
Android Notepad on x86-64  maple river west                      Body and metadata matched
Android Notepad on ARM64   maple river east                      Body and metadata matched

The tests started with the retained-data installations from the preceding
gate. Both public signatures matched the enrolled update certificate and
the reviewed manifests. The CA chain, revocation list and bundle hashes passed.

At 50% reported progress, the test paused the RAUC writer, flushed pending
writes and stopped only the disposable VM. Before and after restart, a block
near the start of B matched 1.3.11 and a block near the end still matched
1.3.10. The active A root matched the complete 1.3.10 hash. The installed
updater reported the interrupted request and refused to authorize reboot to B.
A new request reverified the signed bundle, completed the full B write, and
selected B. Independent readback matched the signed 1.3.11 root.

For the failed-boot test, the test configuration suppressed the graphical
session only on B. Each ordinary guest booted B, reported a failed health
check, restarted itself and booted A. Each boot unlocked encrypted state with
the fixture credential. No operator selected A. Graphical login worked, the
launcher opened the app, and the retained content was visible. Read-only audits
of the powered-off disks confirmed both root payloads, the failed B trial
flag, the successful A flag and the unrelated personal file. The archive
SHA-256 was 7be0ac5744bb6f4f8cd34c96618a837ab2d0aa00c71391c6ee7815406da8ca93
and maple.txt matched its original contents. Both Notepad databases passed
SQLite integrity checks and contained their original note text.

This drill covers a controlled QEMU process stop during the inactive-slot
write and a graphical-session failure on first boot. Unflushed physical
storage loss and other interruption points require separate qualification.
The original disks and shipping payloads were read-only. Disposable overlays
are on Seagate. Physical ARM64 testing and release signing for the revised
installer and rescue media remain pending.
""")
    files.add(report_file)
    sums=root/'Recovery-SHA256SUMS'
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(root)}\n' for p in sorted(files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=root,check=True)
    print(report_file,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('attempts',nargs=3,type=int)
    report(p.parse_args().attempts)
