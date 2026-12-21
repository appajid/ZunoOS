"""Check the completed F9 evidence, then save a report and an immutable-input inventory."""
from pathlib import Path
import runpy,sys,shutil,subprocess,json,re
scripts=Path(__file__).resolve().parent
common=runpy.run_path(str(scripts/'f9-arm.py'))
bulk,hd,prior,stage,disks,logs,need,read,sha,ordered,disk_check=(common[n] for n in
    ('bulk','hd','prior','stage','disks','logs','need','read','sha','ordered','disk_check'))
attempt,extract=sys.argv[1:]
need(attempt.isdigit() and extract.isdigit(),'positive attempt IDs')
source=read(logs/'source.json')
need(sha(prior/'signed-1/SHA256SUMS')==source['f8'] and sha(stage)==source['staged'],'F8 staged source')
subprocess.run(['shasum','-a','256','--quiet','-c','signed-1/SHA256SUMS'],cwd=prior,check=True)
recovery=read(logs/'fallback/result.json')
cold=read(logs/'cold/result.json')
clean=read(logs/'clean.json')
parent=stage
for name,pin in [('trial',source['trial']),('fallback',recovery['disk']),('clean',clean['clean']),('cold',cold['disk'])]:
    child=disks/(name+'.qcow2')
    need(disk_check(child,parent)==pin,'frozen chain '+name)
    parent=child
def text(f):return f.read_text(errors='replace')
f=text(logs/'fallback/boot.log')
c=text(logs/'cold/boot.log')
need(recovery['order']==['A','B'] and cold['order']==['B'],'boot sequence')
ordered(f,['GRUB_SELECT slot=A','HEALTH_FAILED slot=A version=1.3.17 reboot_for_bootloader_fallback=1',
           'reboot: Restarting system','GRUB_SELECT slot=B','CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.16','LOGIN_ACTIVE','ZUNO_WINDOWS LAUNCH','reboot: Power down'])
need(f.count('HEALTH_FAILED')==f.count('reboot: Restarting system')==1 and 'CONFIRM_MARKED slot=A' not in f and 'HEALTH_FAILED' not in c and 'GRUB_SELECT slot=A' not in c,'automatic fallback')
ordered(text(logs/'clean.log'),['A_TRY=1','B_OK=1','B_TRY=0','F9_ORIGINAL_GRUB_RESTORED_SELECTION_UNCHANGED'])
data=read(logs/('audit-'+attempt)/'verified.json')
checks=data['checkpoints']
saved=checks['baseline']
need(list(checks)==['baseline','staged','fallback','cold'] and all(r==saved for r in checks.values()),'persistent data')
need(data['system']==read(prior/'signed-1/arm64/roots.json'),'slot hashes')
app=logs/('extract-'+extract)
proof=read(app/'verified.json')
need(proof['zip']==saved['zuno-windows/prefix/drive_c/work/zuno.zip'] and proof['member']==saved['member']
     and text(app/'archive.txt').count('Everything is Ok')==2,'7-Zip readback')
need(sha(disks/(app.name+'.qcow2'))==proof['disk'],'test child')
rescue=read(prior/'rescue-check-1/verified.json')
need(rescue['exit_code']==0 and rescue['rescue_sha256']==source['rescue'],'prior read-only rescue check')
report=f"""# F9 · Automatic recovery after a failed 1.3.17 boot

15 December 2026 · ARM64 QEMU 11.1.2 · HVF · 2 vCPUs · 1 GiB guest RAM

**Passed.** The signed 1.3.17 trial on A failed its desktop health check. ZunoOS restarted once, chose B automatically and confirmed 1.3.16. After removal of the fault a separate cold boot chose B directly. The existing 7-Zip 26.06 x64 icon opened the saved archive on both boots. No runtime or application reinstall was needed.

## What the test exercised

The frozen parent was F8's signed desktop-picker installation, before A's first boot. The parent disk, bundle and signed manifest were rechecked against the F8 evidence. The host verified the enrolled update certificate, revocation list and exact CMS contents. The original F7 1.3.16 B image is an unsigned development derivative. Only the 1.3.17 update was signed.

On an isolated Seagate overlay, the test disabled zuno-session.service only for A through a temporary boot parameter. It made no slot selection and changed neither system partition. In one QEMU process, A recorded a health failure and a restart request without confirmation. B was then selected and confirmed. The harness supplied the encrypted test disk unlock at each boot. Neither ordinary app test used a QA console or a host file share.

| Check | Observed |
|---|---|
| Automatic restart | A → B, one restart and no confirmation of A |
| Boot state after recovery | A_TRY=1, B_OK=1, B_TRY=0 |
| Follow-up boot | B directly, no second failure |
| Launcher verification after fallback | {recovery['launch_check_s']:.2f} s |
| Launcher verification after cold boot | {cold['launch_check_s']:.2f} s |

The timing includes window detection and text recognition. It excludes boot time. The cold boot used a new child with the original GRUB file restored byte for byte while preserving the bootloader's recorded decisions. The clean, frozen [recovered disk](<{disks}/cold.qcow2>) depends on its retained ancestors. It is a private test disk.

## Persistence

Read-only inspection of the original baseline, staged disk, recovered B and final B cold boot found the registration marker and identical SHA-256 values at all four checkpoints. The ZIP passed CRC checks and its only member matched the original 44 bytes. A separate instrumented child of the cold disk also ran the installed Windows 7z.exe through FEX and Wine to test and extract the archive into a fresh directory. Its output and member digest matched. Both full 1 GiB system partitions matched F8.

| Item | SHA-256 |
|---|---|
| FEX + Wine | `{saved['zuno-runtime/fex-wine.squashfs']}` |
| 7zFM.exe | `{saved['zuno-windows/prefix/drive_c/7-Zip/7zFM.exe']}` |
| zuno.zip · 200 bytes | `{proof['zip']}` |
| journey.txt · 44 bytes | `{proof['member']}` |
| A · 1.3.17 | `{data['system']['A']['partition_sha256']}` |
| B · 1.3.16 | `{data['system']['B']['partition_sha256']}` |

## Evidence and scope

[Failure and automatic restart](<{logs}/fallback/boot.log>) · [Recovered desktop](<{logs}/fallback/inside.png>) · [Cold boot](<{logs}/cold/inside.png>) · [Archive test](<{app}/archive.txt>) · [Checkpoint records](<{logs}/audit-{attempt}/verified.json>)

The initial extraction harness expected the obsolete F6 completion marker, although the F8 helper returned success and the correct hashes. After correcting the marker check, a fresh child repeated the test through clean shutdown. Both runs are retained. The known Wine menu registration warning recurred. The ZunoOS launcher and archive operations succeeded. Automatic fsck again requested write access to read-only rescue media. F8 independently checked that same rescue image offline with e2fsck -fn and recorded exit code 0. No new kernel panic, OOM kill or filesystem error appeared in the two desktop tests.

This covers an unconfirmed desktop boot failure in QEMU. Earlier boot failures, other applications and physical ARM64 hardware remain outside this test. Physical ARM64 testing is pending.
"""
src=hd/'sources'
src.mkdir()
for path in sorted(scripts.glob('f9-*.py'))+[scripts/'f8/archive-test.sh',scripts/'test-picker-1312-auto-rollback.py',scripts/'fresh-apps-ui.py']:
    shutil.copyfile(path,src/path.name)
with (hd/'Verified-results.md').open('x') as stream:stream.write(report)
with (hd/'SHA256SUMS').open('x') as mf:
    for path in sorted(hd.rglob('*')):
        if path.is_file() and not path.name.startswith('.') and path!=hd/'SHA256SUMS':
            need(not path.is_symlink(),'unexpected symlink')
            print(sha(path),path.relative_to(hd),sep='  ',file=mf)
subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=hd,check=True)
print(len(text(hd/'SHA256SUMS').splitlines()),'verified',sha(hd/'SHA256SUMS'))
