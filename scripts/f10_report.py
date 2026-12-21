"""Validate the F10 chain and publish a local evidence inventory on HD2."""
import shutil,sys,re,subprocess
from f10_common import (scripts,hd,bulk,disks,logs,need,read,sha,ordered,disk_check,base,prior,proof,
                        expected,source,roots,recovered,frozen,media)
audit,extract=sys.argv[1:]
need(audit.isdigit() and extract.isdigit(),'attempt numbers')
def text(path):
    return path.read_text(errors='replace')
start=read(logs/'source.json')
need(start['bundle']==proof==source['signed'] and start['roots']==roots and start['parent']==str(recovered),'source')
frozen(recovered,start['disk'])
frozen(media/'managed-alpha.raucb',proof['bundle_sha256'])
parent=recovered
results={}
traces={}
for phase in ('retry','updated','cold','repeat'):
    picker=phase=='retry'
    child=disks/(phase+'.qcow2')
    rec=results[phase]=read(logs/phase/'result.json')
    need(disk_check(child,parent,picker)==rec['disk'],'frozen chain '+phase)
    parent=child
    slot,version=('B','1.3.16') if picker else ('A','1.3.17')
    trace=traces[phase]=text(logs/phase/'boot.log')
    need((rec['slot'],rec['version'],rec['unlocks'])==(slot,version,1),'version')
    need(rec['ram']==2**30 and rec['vcpus']==2 and rec['qemu']==dict(major=11,minor=1,micro=2),'QEMU profile')
    need(re.findall('GRUB_SELECT slot=([AB])',trace)==[slot] and not re.search('HEALTH_FAILED|Kernel panic|oom-kill:|EXT4-fs error|SQUASHFS error|ZUNO_FEX_IMPORTED|ZUNO_WINDOWS INSTALLED',trace),'boot integrity')
    steps=['GRUB_SELECT slot='+slot,'ZUNO_FEX_READY sha256='+expected['pack'],'CONFIRM_MARKED slot='+slot,
           f'HEALTHY slot={slot} version={version}','LOGIN_ACTIVE']
    if picker:
        steps+=['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED','INSTALL_WORKER_BEGIN active=B',
                'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',
                'INSTALL_WORKER_COMPLETE verified_exit=0','STAGE_COMPLETE inactive_ready=1 reboot_required=1','ZUNO_UPDATE_UI READY']
        need('Update verified' in text(logs/phase/'installed.txt'),'picker result')
    else:
        steps+=['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
        need(rec['icon']>250 and (logs/phase/'inside.png').is_file(),'app evidence')
    ordered(trace,steps+['reboot: Power down'])
def stamp(marker):
    hits=re.findall(r'\[\s*(\d+\.\d+)\][^\n]*ZUNO_UPDATE_UI '+marker,traces['retry'])
    need(len(hits)==1,'picker event '+marker)
    return float(hits[0])
elapsed=stamp('READY')-stamp('SUBMITTED')
audit_dir=logs/('audit-'+audit)
data=read(audit_dir/'verified.json')
checks=data['checkpoints']
saved=read(base['logs']/'audit-1/verified.json')['checkpoints']['cold']
need(list(checks)==['recovered','retry','updated','cold'] and all(r==saved for r in checks.values()),'F9 persisted data')
need(data['system']==roots,'partition hashes')
app=logs/('extract-'+extract)
record=read(app/'verified.json')
need(record['zip']==expected['zip'] and record['member']==expected['member'] and text(app/'archive.txt').count('Everything is Ok')==2,'archive')
need(sha(disks/(app.name+'.qcow2'))==record['disk'],'extraction child')
rescue=read(prior/'rescue-check-1/verified.json')
need(rescue['exit_code']==0 and rescue['rescue_sha256']==source['rescue'],'rescue check')
for label,state in data['boot'].items():
    need(state['ORDER']=='A B' and state['A_OK']==state['B_OK']=='1' and state['B_TRY']=='0' and state['A_TRY']==str(int(label=='recovered')),'trial state')
traces['extraction']=text(app/'boot.log')
def occurrences(msg):
    return ', '.join(label for label,t in traces.items() if msg in t) or 'none'
need('NtQueryInformationThread failed' in traces['cold'],'cold boot warning')
report=f"""# F10 · Retrying the signed 1.3.17 update from recovered slot B

16 December 2026 · ARM64 QEMU 11.1.2 · HVF · 2 vCPUs · 1 GiB RAM

**Passed.** From F9’s recovered 1.3.16 desktop on B, the picker accepted the original signed 1.3.17 bundle. A booted directly and confirmed itself on the next start and two additional cold starts. Each time, the existing 7-Zip launcher opened the saved archive through FEX + Wine. No reinstallation was needed.

## Retry and boot sequence

The parent was the frozen F9 cold disk after automatic fallback and removal of the injected fault. Slot B is the unsigned F7 development derivative of 1.3.16. The signature covers the 1.3.17 update to A. The host rechecked the embedded CMS against the enrolled public certificates, original manifest and root image digest. The desktop picker saw just one bundle on a read-only share. The guest verified the manifest and payload before reporting the update ready in {elapsed:.2f} seconds from submission.

The retry cleared A_TRY from 1 to 0. B_OK remained 1 and B_TRY remained 0. The original GRUB configuration was identical at all four inspection points. QEMU disk maps showed no writes to B during the retry. Neither system partition was written by the subsequent ordinary boots. Both full partition hashes matched F8. The previous trial left the same 1.3.17 system image on A. Matching hashes alone cannot distinguish a retry from the original staging. The [picker log](<{logs}/retry/boot.log>) also records a fresh installation worker, verified completion and reboot request.

| Start | Confirmed desktop | Launcher check | Evidence |
|---|---|---|---|
| Recovered B | 1.3.16 | Update staged | [Picker](<{logs}/retry/installed.png>) |
| First A | 1.3.17 | {results['updated']['launch_check_s']:.2f} s | [Archive](<{logs}/updated/inside.png>) |
| Cold A | 1.3.17 | {results['cold']['launch_check_s']:.2f} s | [Archive](<{logs}/cold/inside.png>) |
| Repeat cold A | 1.3.17 | {results['repeat']['launch_check_s']:.2f} s | [Archive](<{logs}/repeat/inside.png>) |

Each ordinary start used a new QEMU process and child disk with one test-disk unlock. No update share or runtime installer was attached to the A boots. Each reached login and powered off cleanly. Times include window detection and text recognition. They exclude boot time.

## Data integrity

Read-only inspection compared recovered B, the staged retry, first confirmed A and cold A with F9’s saved record. All four retained the application registration and the exact hashes below. The ZIP passed CRC verification and contained only the original 44-byte journey.txt. On a separate instrumented child of cold A, the installed Windows 7z.exe tested and extracted it into a new directory. The extracted contents matched the original SHA-256. The repeat cold boot was an extra GUI check.

| Item | SHA-256 |
|---|---|
| FEX + Wine runtime | `{saved['zuno-runtime/fex-wine.squashfs']}` |
| 7zFM.exe | `{saved['zuno-windows/prefix/drive_c/7-Zip/7zFM.exe']}` |
| zuno.zip · 200 bytes | `{record['zip']}` |
| journey.txt · 44 bytes | `{record['member']}` |
| A · 1.3.17 | `{roots['A']['partition_sha256']}` |
| B · 1.3.16 | `{roots['B']['partition_sha256']}` |
| Signed manifest | `{proof['manifest_sha256']}` |
| Update bundle | `{proof['bundle_sha256']}` |

[Input hashes](<{logs}/source.json>) · [Checkpoint comparison](<{audit_dir}/verified.json>) · [Windows extraction](<{app}/archive.txt>) · [Private test disks on Seagate](<{disks}>)

## Observations and limits

Wine logged `NtQueryInformationThread failed` in the following logs ({occurrences('NtQueryInformationThread failed')}). Its menu builder warning also appeared ({occurrences('winemenubuilder.exe -a -r')}). The desktop checks opened the correct archive and showed the original filename. The warnings remain unresolved. No kernel panic, out-of-memory kill or fallback occurred in the desktop checks.

The first audit stopped before launching rescue because of a missing Python import. The corrected audit completed. During rescue startup, automatic fsck requested writes to the read-only rescue device and exited with status 8. F8’s separate offline read-only check of this exact rescue image recorded exit code 0. The four subject disks stayed read-only during inspection.

This qualifies the signed retry with 7-Zip on ARM64 QEMU. Physical ARM64 testing remains pending.
"""
src=hd/'sources'
src.mkdir()
for path in sorted(scripts.glob('f10_*.py'))+[scripts/name for name in (
    'f9-arm.py','f8-kit.py','f8/archive-test.sh','fresh-apps-ui.py','check-signed-1313-backups.py',
    'check-1312-r2-pressure.py','test-picker-1312-auto-rollback.py')]:
    dst=src/path.relative_to(scripts)
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(path,dst)
with (hd/'Verified-results.md').open('x') as stream:stream.write(report)
with (hd/'SHA256SUMS').open('x') as mf:
    for path in sorted(hd.rglob('*')):
        if path.is_file() and not path.name.startswith('.') and path!=hd/'SHA256SUMS':
            need(not path.is_symlink(),'unexpected symlink')
            print(sha(path),path.relative_to(hd),sep='  ',file=mf)
subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=hd,check=True)
print(len(text(hd/'SHA256SUMS').splitlines()),'verified',sha(hd/'SHA256SUMS'))
