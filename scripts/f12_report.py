"""Read back the disk chain, GUI and CLI records before writing the F12 evidence index."""
import shutil,subprocess,re,hashlib
from PIL import Image
from f12_common import (scripts,logs,disks,hd,need,verify,read,frozen,sha,ordered,roots,proof,start,source,
                        pin,exe_pin,fm,disk_check,prior)
def text(path):return path.read_text(errors='replace')
initial=read(logs/'source.json')
need(verify()==initial,'source changed')
dirs={}
runs={}
trace={}
parent=start
for phase in ('update','prepare','runtime','guided','create','cold','extract'):
    file,=logs.glob(phase+'-*/result.json')
    d=dirs[phase]=file.parent
    r=runs[phase]=read(file)
    child=disks/(d.name+'.qcow2')
    need(r['parent']==(str(parent) if phase=='update' else parent.name),'order '+phase)
    if phase in ('create','extract'):
        fixture=disks/(d.name+'-fixture.qcow2')
        need(disk_check(fixture,parent)==r['fixture'],'fixture chain')
        parent=fixture
    need(disk_check(child,parent,phase=='update')==r['disk'],'image '+phase)
    parent=child
    log=trace[phase]=text(d/('inspection.log' if phase=='prepare' else 'boot.log'))
    if phase=='prepare':
        ordered(log,[roots['A']['partition_sha256']+'  /dev/vdb4',roots['B']['partition_sha256']+'  /dev/vdb5',
                     'F12_NO_WINDOWS_NO_RUNTIME','7z2606-x64.exe: OK','F12_ONLY_INSTALLER_STAGED','reboot: Power down'])
        continue
    slot,version=('B','1.3.16') if phase=='update' else ('A','1.3.17')
    need(re.findall('GRUB_SELECT slot=([AB])',log)==[slot] and not re.search('HEALTH_FAILED|Kernel panic|Oops:|oom-kill:|EXT4-fs error|SQUASHFS error',log),'health '+phase)
    events=['GRUB_SELECT slot='+slot]
    if phase!='update':events+=['ZUNO_FEX_ABSENT' if phase=='runtime' else 'ZUNO_FEX_READY sha256='+pin]
    events+=['CONFIRM_MARKED slot='+slot,f'HEALTHY slot={slot} version={version}','LOGIN_ACTIVE']
    if phase=='update':
        events+=['ZUNO_UPDATE_UI SUBMITTED','ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',
                 'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY']
    elif phase in ('runtime','guided','cold'):
        need(r['vcpus']==2 and r['ram']==2**30 and r['unlocks']==1 and 'debug-shell.service' not in log,'ordinary guest')
        need(len(r['media'])==int(phase=='runtime'),'runtime media')
        need(r['initial_pixels']>250 if phase=='cold' else r['initial_pixels']==0,'initial icon')
        if phase=='runtime':
            events+=['ZUNO_F7_PANEL absent','ZUNO_F7_REVIEW','ZUNO_FEX_IMPORTED','ZUNO_F7_INSTALL_DONE','ZUNO_F7_PANEL staged']
        else:
            if phase=='guided':
                events+=['ZUNO_GUIDED FILE_CLICK count=1','ZUNO_GUIDED FILE_CLICK count=2','ZUNO_GUIDED REVIEW',
                         'ZUNO_GUIDED CONFIRMED','ZUNO_WINDOWS INSTALLED','ZUNO_GUIDED INSTALLED']
                need(r['launcher_pixels']>250 and 'Remove 7-Zip' in text(d/'launcher.txt'),'new icon')
            events+=['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
            toolbar=text(d/(r['window']+'.txt'))
            need('Extract' in toolbar and 'Test' in toolbar,'toolbar')
    else:
        archive=text(d/'archive.txt')
        need('7-Zip 26.06 (x64)' in archive and 'Finished with result: success' in archive and 'F6_ARCHIVE_OK' in archive,'CLI')
        need(archive.count('Everything is Ok')==(1 if phase=='create' else 2),'verification')
        for s in (fm,pin,exe_pin):need(s in text(d/'readback.txt'),'readback')
    ordered(log,events+['reboot: Power down'])
for marker,key in [('ZUNO_FEX_IMPORTED','runtime'),('ZUNO_WINDOWS INSTALLED','guided')]:
    need(all(log.count(marker)==int(name==key) for name,log in trace.items()),'single install '+marker)
created=runs['create']
extracted=runs['extract']
need(created['zip']==extracted['zip'] and created['member']==extracted['member']==hashlib.sha256(
    b'F6 7-Zip on ARM64\r\nSaved across cold boots\r\n').hexdigest(),'cold data')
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
with Image.open(hd.parent/'f6-r1/arm64/install-1/inside.png') as ref,Image.open(dirs['cold']/'inside.png') as shot:
    for box in ((129,262,187,274),(130,123,230,139)):
        need(locate(shot.convert('RGB'),ref.convert('RGB').crop(box)),'archive path and member')
print('Signed chain, installer, launcher and archive checks passed')
def link(name,file,caption):
    return f'[{caption}](<{dirs[name]}/{file}>)'
def peak(phase):
    return re.search(r'Memory peak: ([^\r\n]+)',text(dirs[phase]/'archive.txt'))[1]
runtime,guided,cold=[runs[n] for n in ('runtime','guided','cold')]
def stamp(s):
    return float(re.search(r'\[\s*(\d+\.\d+)\][^\n]*ZUNO_GUIDED '+s,trace['guided'])[1])
rescue=read(prior/'rescue-check-1/verified.json')
need(rescue['exit_code']==0 and rescue['rescue_sha256']==source['rescue'],'rescue identity')
report=f"""# F12 · Fresh Windows support and 7-Zip on signed 1.3.17

16 December 2026 · ARM64 QEMU · HVF · 2 vCPUs · 1 GiB RAM

**Passed.** The clean ARM64 installation accepted the signed update. From the 1.3.17 desktop, System Settings installed FEX + Wine, Files installed 7-Zip 26.06 x64, and the launcher opened it. After a cold boot, the launcher opened the saved ZIP with the original member. The installed Windows command-line tool verified the archive and extracted the exact original bytes.

## Starting state

The starting disk came from the earlier clean 1.3.16 B rehearsal. It is independent of the Windows app disks from F7 through F11. This run installed the runtime and app from scratch. It reused the existing base OS installation.

The host checked the clean-install inventory and read-only backing chain, verified the 1.3.17 CMS and compared the embedded signature with the offline signer’s output. The desktop picker on B verified the manifest and payload and staged A. Rescue read both full partitions before writing any test input. They matched the signed A reference and the stock B reference. Subsequent disk maps showed no further writes to either root.

A read-only inspection of encrypted storage found no Windows workspace, Wine drive, FEX + Wine package, 7-Zip installer or installed 7-Zip executable. The harness then copied just the pinned installer to the Files directory on a private overlay. Settings showed Windows support was off. Only the runtime installation boot had the optional read-only package attached.

{link('update','installed.png','Picker confirmation')} · {link('prepare','inspection.log','Preinstall checks')} · {link('runtime','panel.png','Settings before install')}

## Measured results

| Check | Observed | Evidence |
|---|---|---|
| Settings installation | {runtime['runtime_s']:.2f} s to confirmation | {link('runtime','result.png','Installed')} |
| Files search, double-click and guided installation | {guided['guided_s']:.2f} s total | {link('guided','installer-review.png','Review')} |
| Confirm to installed, guest log | {stamp('INSTALLED')-stamp('CONFIRMED'):.2f} s | {link('guided','boot.log','Events')} |
| First launch from the new icon | {guided['launch_check_s']:.2f} s | {link('guided',guided['window']+'.png','Window')} |
| Launch after cold boot | {cold['launch_check_s']:.2f} s | {link('cold','inside.png','Saved archive')} |

One run per timing. Launch checks include toolbar recognition and exclude boot. Neither the first app install nor the ordinary cold boot used an attached runtime installer, host share or debug console. Each ordinary session shut down cleanly. The signed A root was confirmed on every 1.3.17 boot.

The runtime file uses 233.04 MiB. Guest du recorded {created['prefix_kib']/1024:.2f} MiB for the Wine prefix including 7-Zip before archive creation. This excludes the separate user installer and VM disk overhead. The guest reported 512 MiB of ZRAM. The systemd service reported a peak of {peak('create')} during creation and {peak('extract')} during test and extraction. These are per-operation readings. They do not measure whole-VM idle memory.

## Saved data

Two instrumented child boots ran the installed x64 7z.exe under the Windows app account. The first created a new zuno.zip from a 44-byte journey.txt and removed the input file. A normal cold boot in between reopened the ZIP graphically from the launcher. The second instrumented boot tested and extracted to a new folder. Both commands succeeded. The archive hash stayed identical, and the extracted file matched the original. The Windows executable and runtime hashes matched before and after the cold boot.

{link('create','archive.txt','Create')} · {link('cold','initial.png','Persistent icon')} · {link('extract','archive.txt','Test and extract')} · {link('extract','readback.txt','Readback')}

| Item | SHA-256 |
|---|---|
| Signed manifest | `{proof['manifest_sha256']}` |
| A · 1.3.17 | `{roots['A']['partition_sha256']}` |
| B · 1.3.16 | `{roots['B']['partition_sha256']}` |
| FEX + Wine | `{pin}` |
| Installer | `{exe_pin}` |
| 7zFM.exe | `{fm}` |
| zuno.zip | `{created['zip']}` |
| journey.txt | `{created['member']}` |

## Limits and diagnostics

Wine reported OLE/RPC, SetupAPI, menu-builder, missing GnuTLS and 32-bit rundll32 diagnostics during initialization. The x64 offline archive workflow succeeded. Windows networking, certificate handling, 32-bit software and other applications remain unqualified. No signed payload or optional package was modified. No desktop boot reported a kernel panic, OOM kill or fallback.

The logs retain early firmware messages and the systemd bpf-restrict-fs load warning. The automatic filesystem check on read-only rescue media requested write access and returned status 8. The earlier independent read-only check of the same rescue image returned 0. This test does not assess filesystem isolation.

[Private VM disks](<{disks}>) · [Input inventory](<{logs}/source.json>)

Physical ARM64 testing remains pending.
"""
src=hd/'sources'
src.mkdir()
for path in sorted(scripts.glob('f12_*.py'))+[scripts/name for name in (
    'f10_common.py','f9-arm.py','f8-kit.py','f6/archive-test.sh','fresh-apps-ui.py','check-1312-r2-pressure.py',
    'test-picker-1312-auto-rollback.py','check-signed-1313-backups.py')]:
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
