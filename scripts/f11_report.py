"""Match Settings, launch, data and disk evidence before recording F11."""
import re,shutil,subprocess,sys
from PIL import Image
from f11_common import (prev,hd,logs,disks,scripts,need,ordered,sha,read,phases,inputs,expected,
                        roots,pin,bad,source,start,disk_check)
def text(path):
    return path.read_text(errors='replace')
args=sys.argv[1:]
need(len(args)==2 and all(arg.isdigit() for arg in args),'audit and extraction IDs')
audit=logs/('audit-'+args[0])
extract=logs/('extract-'+args[1])
need(inputs()==read(logs/'source.json'),'input inventory')
prior=read(prev.logs/'audit-2/verified.json')['checkpoints']['cold']
inspection=read(audit/'verified.json')
need(inspection['system']==roots,'partition hashes')
run={}
folders={}
parent=start
for phase in phases:
    file,=logs.glob(phase+'-*/result.json')
    d=folders[phase]=file.parent
    record=run[phase]=read(file)
    child=disks/(d.name+'.qcow2')
    need(record['phase']==phase and record['parent']==parent.name and disk_check(child,parent)==record['disk'],'chain '+phase)
    parent=child
    log=text(d/'boot.log')
    need(record['qemu']==dict(major=11,minor=1,micro=2) and record['ram']==2**30 and record['vcpus']==2 and record['unlocks']==1,'guest')
    need(len(record['media'])==int(phase in ('damaged','install')),'media')
    need(re.findall('GRUB_SELECT slot=([AB])',log)==['A'] and not re.search('HEALTH_FAILED|Kernel panic|oom-kill:|EXT4-fs error|SQUASHFS error|ZUNO_WINDOWS INSTALLED|debug-shell.service',log),'health '+phase)
    events=['GRUB_SELECT slot=A','ZUNO_FEX_READY sha256='+pin if phase in ('remove','restored') else 'ZUNO_FEX_ABSENT',
            'CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.17','LOGIN_ACTIVE']
    if phase!='restored':
        events+=['ZUNO_F7_REVIEW','ZUNO_F7_CANCEL','ZUNO_F7_REVIEW']
        events+=dict(remove=['ZUNO_F7_REMOVE_DONE'],missing=['ZUNO_F7_MEDIA_REQUIRED'],damaged=['ZUNO_FEX_IMPORT_REFUSED'],
                     install=['ZUNO_FEX_IMPORTED','ZUNO_F7_INSTALL_DONE'])[phase]
        need(record['after_pixels']==0 and 'unavailable' in text(d/'after.txt').lower(),'hidden icon')
        need(log.count('ZUNO_F7_REVIEW')==2 and log.count('ZUNO_F7_CANCEL')==1,'review count')
        need(log.count('ZUNO_FEX_IMPORTED')==int(phase=='install') and log.count('ZUNO_F7_REMOVE_DONE')==int(phase=='remove'),'single operation')
    else:
        events+=['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
    ordered(log,events+['reboot: Power down'])
    need((record['initial_pixels']>250)==(phase in ('remove','restored')),'initial icon')
    saved=prior.copy()
    if phase in ('remove','missing','damaged'):del saved['zuno-runtime/fex-wine.squashfs']
    need(inspection['checkpoints'][phase]==saved,'F10 data '+phase)
    need('F11_END_'+phase in text(audit/'inspection.log'),'read-only inspection')
# Match the same ZIP path and member glyphs as the verified F10 desktop.
def locate(im,template):
    w,h=template.size
    buf=im.tobytes()
    row=template.tobytes()[7*w*3:8*w*3]
    idx=-1
    while True:
        idx=buf.find(row,idx+1)
        if idx<0:return False
        y,x=divmod(idx//3,im.width)
        if idx%3==0 and im.crop((x,y-7,x+w,y-7+h)).tobytes()==template.tobytes():return True
with Image.open(prev.hd.parent/'f6-r1/arm64/install-1/inside.png') as ref:
    for path in (prev.logs/'repeat/inside.png',folders['restored']/'inside.png'):
        with Image.open(path) as screen:
            for box in ((129,262,187,274),(130,123,230,139)):
                need(locate(screen.convert('RGB'),ref.convert('RGB').crop(box)),'ZIP path and member')
proof=read(extract/'verified.json')
need(proof['zip']==prior['zuno-windows/prefix/drive_c/work/zuno.zip'] and proof['member']==prior['member'],'Windows extraction')
need(text(extract/'archive.txt').count('Everything is Ok')==2 and proof['disk']==sha(disks/(extract.name+'.qcow2')),'CLI child')
need(disk_check(disks/(extract.name+'-fixture.qcow2'),parent),'fixture backing')
rescue=read(prev.prior/'rescue-check-1/verified.json')
need(rescue['exit_code']==0 and rescue['rescue_sha256']==source['rescue'],'rescue check')
def link(phase,shot='result'):
    return f'[View](<{folders[phase]}/{shot}.png>)'
warnings=[]
for phase,d in list(folders.items())+[('extraction',extract)]:
    trace=text(d/'boot.log')
    for warning in ('winemenubuilder.exe -a -r','NtQueryInformationThread failed'):
        if warning in trace:warnings.append(f'{phase} (`{warning}`)')
warnings=', '.join(warnings) or 'none'
fsck='fsck exited with status code 8' in text(audit/'inspection.log')
report=f"""# F11 · Windows support after a signed 1.3.17 retry

16 December 2026 · ARM64 QEMU 11.1.2 · HVF · 2 vCPUs · 1 GiB RAM

**Passed.** Removing the optional runtime hid the 7-Zip launcher. System Settings refused both a missing package and a damaged copy. Reinstalling the approved FEX + Wine package and restarting without media restored the original icon. The installed 7-Zip 26.06 x64 opened its saved ZIP, tested it and extracted the original file. Only the runtime was reinstalled.

## Desktop checks

Each row used a new VM process and a child of the previous powered-off disk. The starting point was the last F10 cold boot on confirmed 1.3.17 A. All five ordinary sessions confirmed A and shut down cleanly. Each Settings operation was first cancelled and then confirmed. No guest debug console or host directory share was attached for these steps.

| Step | Result | Seconds | Screenshot |
|---|---|---:|---|
| Remove support | Launcher hidden immediately | {run['remove']['seconds']:.2f} | {link('remove','after')} |
| Restart, install without media | Required a package | {run['missing']['seconds']:.2f} | {link('missing')} |
| Try a same-size damaged package | Import refused | {run['damaged']['seconds']:.2f} | {link('damaged')} |
| Install approved package | Staged for next start | {run['install']['seconds']:.2f} | {link('install')} |
| Restart without media | 7-Zip opened zuno.zip and showed journey.txt | {run['restored']['launch_check_s']:.2f} | {link('restored','inside')} |

Settings timings use the host clock from clicking confirm until the guest status event arrives. Launch timing includes screen recognition. All exclude boot time. The package is 244,355,072 bytes. No 7-Zip installer was supplied.

## Persistence

Read-only rescue inspection checked the five encrypted checkpoints. Each retained the app registration, the exact Windows executable, the original 200-byte ZIP, its CRC and its only member. The runtime file was absent after removal and both refusals. The approved runtime matched its original hash at staging and after restart. No temporary import file remained. The final full A and B partitions matched the F10 references.

| Item | SHA-256 |
|---|---|
| FEX + Wine | `{pin}` |
| Damaged package refused | `{bad}` |
| 7zFM.exe | `{prior['zuno-windows/prefix/drive_c/7-Zip/7zFM.exe']}` |
| zuno.zip | `{proof['zip']}` |
| journey.txt · 44 bytes | `{proof['member']}` |

A separate instrumented child of the restored disk ran the installed Windows 7z.exe through FEX and Wine. Both the archive test and extraction succeeded. SHA-256 of the extracted file matched F10.

## Observations and limits

Settings gives the same generic message for missing and damaged media. The service log distinguishes `ZUNO_F7_MEDIA_REQUIRED` from `ZUNO_FEX_IMPORT_REFUSED`. A future build should tell users when to attach a package and when to replace it. The signed system remained unchanged.

Wine diagnostics from this run were {warnings}. The application checks succeeded. The five ordinary boots repeated F10’s early firmware image errors and systemd bpf-restrict-fs load warning. Each proceeded to a confirmed desktop. This test does not establish filesystem isolation. QEMU also warns that the monitor command-line syntax is deprecated. {"Automatic fsck on read-only rescue media returned status 8. F8’s independent read-only check of that same rescue image returned 0." if fsck else ""}

This test covers the F10 ARM64 QEMU disk lineage and 7-Zip. It does not qualify a fresh installation, other Windows apps or physical ARM64 hardware. Physical ARM64 testing remains pending.

[Checkpoint hashes](<{audit}/verified.json>) · [Windows extraction](<{extract}/archive.txt>) · [Private disk chain](<{disks}>) · [Input identities](<{logs}/source.json>)
"""
src=hd/'sources'
src.mkdir()
for path in sorted(scripts.glob('f11_*.py'))+[scripts/name for name in (
    'f10_common.py','f9-arm.py','f8/archive-test.sh','fresh-apps-ui.py','check-1312-r2-pressure.py','test-picker-1312-auto-rollback.py')]:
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
