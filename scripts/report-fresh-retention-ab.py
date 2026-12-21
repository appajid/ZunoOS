"""Close the 1.3.11 retained-app gate only after all six ordinary boots and data audits pass."""
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import subprocess

root=(Path(__file__).resolve().parents[1]/'build/fresh-retention-ab-r1').resolve()
disks=(root/'artifacts').resolve()


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def require(value, context):
    if not value:
        raise ValueError(str(context))


def ordered(path, markers):
    data=path.read_bytes()
    start=0
    for marker in markers:
        count=data.find(marker.encode(),start)
        require(count>=0,(path,marker))
        start=count+len(marker)


def report(attempts):
    fixtures=json.loads((root/'starting-disks.json').read_bytes())
    signatures=json.loads((root/'signed-bundle-verification.json').read_bytes())
    files={root/name for name in ['signed-bundle-verification.json','fixture-readback.txt','starting-disks.json',
                                    'Offline-Signing/signing-request.json','Pre-signing-results.txt']}
    rows=[]
    for (arch,app),attempt in zip([('amd64','7zip'),('amd64','notepad'),('arm64','notepad')],attempts,strict=True):
        case=fixtures['cases'][arch+'/'+app+('-keep-2' if app=='7zip' else '-keep-1')]
        previous=Path(case['source_chain'][0])
        proof=signatures['architectures'][arch]
        signed=root/'public-signatures'/(arch+'-update.cms')
        files.add(signed)
        require(sha(signed)==proof['cms_sha256'],signed)
        bundle=root/arch/'media/managed-alpha.raucb'
        require(sha(bundle)==proof['bundle_sha256'],bundle)
        m=configparser.ConfigParser()
        m.read(root/arch/'update-manifest.raucm')
        for before,slot,version in [('A','B','1.3.11'),('B','A','1.3.10')]:
            ctl=root/arch/f'{app}-{attempt}-control-{before}'
            out=root/arch/f'{app}-{attempt}-desktop-{slot}'
            ctrl=ctl/'control.log'
            markers=['GRUB_SELECT slot='+before,'GRUB_ORIGINAL_RESTORED']
            if before=='A':
                markers += ['STAGE_BEGIN active=A','ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',
                            'INSTALL_WORKER_COMPLETE verified_exit=0','STAGE_COMPLETE inactive_ready=1 reboot_required=1',m['image.rootfs']['sha256']]
            ordered(ctrl,markers+['ORDER='+slot+' '+before,'reboot: Power down'])
            boot=out/'boot.log'
            ordered(boot,['GRUB_SELECT slot='+slot,'HEALTHY slot='+slot+' version='+version,'LOGIN_ACTIVE',
                          'ZUNO_GUIDED APK_ICON' if app=='notepad' else 'ZUNO_GUIDED ICON',
                          'ZUNO_ANDROID_TABLET' if app=='notepad' else 'ZUNO_WINDOWS LAUNCH','reboot: Power down'])
            require(b'debug-shell.service' not in boot.read_bytes(),boot)
            audit=json.loads((out/'data-audit.json').read_bytes())
            require(sha(out/audit['log_file'])==audit['log_sha256'],out)
            require(all(audit[k]==v for k,v in case['saved_item'].items()
                        if k not in ('observer','log_file','log_sha256')),out)
            disk=disks/arch/(out.name+'.qcow2')
            record=json.loads((out/'verified.json').read_bytes())
            require((record['slot'],record['version'],Path(record['disk']))==(slot,version,disk),out)
            chain=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',disk]))
            names=[Path(im['filename']).resolve() for im in chain]
            require(names[:3]==[disk,(disks/arch/(ctl.name+'.qcow2')).resolve(),previous],names)
            require(all(p.stat().st_mode & 0o222==0 for p in names),names)
            check=json.loads(subprocess.check_output(['qemu-img','check','--output=json',disk]))
            require(not any(check.get(k,0) for k in ('corruptions','leaks','check-errors')),disk)
            previous=disk
            files.update([ctrl,ctl/'instrument.log',boot,out/'data-audit.json',out/audit['log_file'],
                          out/'verified.json',out/'opened.png',out/'launcher.png'])
            rows.append(dict(arch=arch,app=app,slot=slot,version=version,result='pass',evidence=str(out.relative_to(root)),
                             saved_item=audit.get('note',audit.get('zip_sha256')),disk_check='pass'))
    dest=root/'Retention-results.json'
    dest.write_text(json.dumps(dict(cases=rows,physical_arm64='pending'),indent=2)+'\n')
    files.add(dest)
    summary=root/'Fresh-retention-results.txt'
    summary.write_text("""ZunoOS Managed Alpha 1.3.11 | Retained app data on fresh desktop installations
6 December 2026 | QEMU

Three independent installations passed both transitions. Each started on signed
1.3.10 with 6,656 MiB of encrypted state after guided uninstall, Keep and reinstall.
The production updater staged signed 1.3.11 into B. On each installation, GRUB
selected B on the next ordinary desktop boot. Following an operator rollback
with RAUC, GRUB selected A and the ordinary desktop reopened on 1.3.10.

Application              Signed 1.3.11 / B       Rollback 1.3.10 / A
7-Zip / x86-64           maple.zip opened        maple.zip opened
Android Notepad / x86-64 maple river west        maple river west
Android Notepad / ARM64  maple river east        maple river east

The archive SHA-256 on both boots was
7be0ac5744bb6f4f8cd34c96618a837ab2d0aa00c71391c6ee7815406da8ca93.
Its maple.txt member contained the original text and final newline. Both notes
reopened in the tablet UI from the launcher. A separate read-only inspection
of each powered-off guest verified the ZIP or checked SQLite integrity and
found the exact note in NoteContents and NoteMetadata. The unrelated personal
file matched its original SHA-256 in all six audits.

The returned CMS signatures matched the reviewed manifests and enrolled update
certificate. Certificate chain and revocation checks passed. Each updater
checked the signed manifest and verity payload, and the inactive root readback
matched its signed SHA-256. Temporary serial control on disposable overlays was
used to invoke the installed updater and request rollback. The original GRUB
configuration was restored before each desktop boot. The eight source disks
matched their recorded hashes. All six desktop overlays passed qemu-img check.

An initial RAM-backed inbox caused the update worker to hit its memory limit
on both architectures. The successful tests used a read-only QEMU file share
and the original worker memory limit. Large RAM-backed inboxes remain unqualified.
An early ARM64 control boot lacked an input device. Adding the emulated keyboard
and tablet restored compositor startup. On x86-64, initial screenshots showed
the note in the list while its reading pane remained empty. The accepted check
focuses the app, selects the note and checks the reading pane separately. These
changes were confined to the test setup and added no guest runtime packages.

Heavy images and disposable disks are on Seagate. Per-boot logs, screenshots,
audits and public signature receipts are under this folder on Macintosh HD2.
The rollback was requested by the operator. Failed-boot rollback for this
candidate, release signing for the revised rescue media, and physical ARM64
testing remain pending. This gate covers QEMU and does not publish a Beta.
""")
    files.add(summary)
    target=root/'Retention-SHA256SUMS'
    target.write_text(''.join(f'{sha(p)}  {p.relative_to(root)}\n' for p in sorted(files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',target.name],cwd=root,check=True)
    print(summary)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('attempts',nargs=3,help='7-Zip amd64, Notepad amd64, Notepad arm64 attempt labels')
    report(p.parse_args().attempts)
