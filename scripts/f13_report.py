"""Check both branches independently before sealing the evidence inventory."""
import hashlib,re,shutil,subprocess,sys
from PIL import Image
from f13_common import (hd,bulk,logs,disks,scripts,need,read,save,sha,frozen,ordered,inputs,
    baseline,prev,start,choices,steps,roots,pin,fm,exe_pin,disk_check,source)
def text(path):return path.read_text(errors='replace')
def shot(directory,name):
    with Image.open(directory/(name+'.png')) as im:return im.convert('RGB')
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
attempt=sys.argv[1]
need(attempt.isdigit(),'audit number')
audit=logs/('audit-'+attempt)
state=read(audit/'verified.json')
need(state['system']==roots,'system readbacks')
need(sha(prev.hd/'SHA256SUMS')=='b4aeb49ad5b2fba8230cc61d7c0bf0dcaf739772ef5504f6dfb03aab8daae7a7','F12 identity')
need(read(logs/'source.json')==inputs(),'input validation')
reference=shot(hd.parent/'f6-r1/arm64/install-1','inside')
welcome=shot(prev.logs/'guided-1','opened3').crop((129,262,186,274))
records=state['checkpoints']
need(records['baseline']['hashes']['member']==baseline['member'],'baseline member')
dirs={}
rows={}
cli={}
for choice in choices:
    parent=start
    for stage in steps:
        key=choice+'-'+stage
        file,=logs.glob(key+'-*/result.json')
        d=dirs[key]=file.parent
        r=rows[key]=read(file)
        child=disks/(d.name+'.qcow2')
        need(state['disks'][key]==child.name and r['parent']==str(parent) and disk_check(child,parent)==r['disk'],'disk '+key)
        parent=child
        log=text(d/'boot.log')
        need(r['choice']==choice and r['stage']==stage and r['vcpus']==2 and r['ram']==2**30 and r['unlocks']==1,'profile')
        need(re.findall('GRUB_SELECT slot=([AB])',log)==['A'] and not re.search('HEALTH_FAILED|Kernel panic|Oops:|oom-kill:|EXT4-fs error|SQUASHFS error|debug-shell.service|ZUNO_FEX_IMPORTED',log),'health')
        events=['GRUB_SELECT slot=A','ZUNO_FEX_READY sha256='+pin,'CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.17','LOGIN_ACTIVE']
        if stage=='remove':
            events+=['ZUNO_GUIDED REMOVE_REVIEW','ZUNO_GUIDED REMOVE_REVIEW','ZUNO_WINDOWS REMOVED remove-'+choice,'ZUNO_GUIDED REMOVED']
            need(log.count('ZUNO_WINDOWS REMOVED')==1 and r['cancelled']==r['initial']>250 and r['refreshed']==r['removed']==0,'cancel then uninstall')
            for tag in ['default','before-cancel','reopened','selected']:
                delete=tag=='before-cancel' or (tag=='selected' and choice=='delete')
                need(('permanently delete' if delete else 'available after reinstalling') in text(d/(tag+'.txt')),'choice '+tag)
        else:
            if stage=='reinstall':
                need(r['initial']==0 and r['restored']>250,'reinstall icon')
                events+=['ZUNO_GUIDED FILE_CLICK count=2','ZUNO_GUIDED REVIEW','ZUNO_GUIDED CONFIRMED','ZUNO_WINDOWS INSTALLED','ZUNO_GUIDED INSTALLED']
            else:need(r['initial']>250,'cold icon')
            events+=['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
            if choice=='keep':
                for box in ((129,262,187,274),(130,123,230,139)):
                    need(locate(shot(d,'inside'),reference.crop(box)),'ZIP path and member')
            else:
                need(locate(shot(d,'workspace'),welcome),'default welcome file')
        ordered(log,events+['reboot: Power down'])
        rec=records[key]
        need(rec['registered']==(stage!='remove'),'registration')
        hashes=rec['hashes']
        need(hashes['zuno-runtime/fex-wine.squashfs']==pin and hashes['zuno-user/7z2606-x64.exe']==exe_pin,'installer and runtime')
        if stage!='remove':need(hashes['zuno-windows/prefix/drive_c/7-Zip/7zFM.exe']==fm,'executable')
        if choice=='keep':
            need(hashes['zuno-windows/prefix/drive_c/work/zuno.zip']==baseline['zip'] and hashes['member']==baseline['member'],'retained data')
        else:need(rec['workspace']==('absent' if stage=='remove' else 'welcome only'),'workspace deletion')
    file,=logs.glob(choice+'-archive-*/result.json')
    d=dirs[choice+'-archive']=file.parent
    data=cli[choice]=read(file)
    fixture=disks/(d.name+'-fixture.qcow2')
    need(disk_check(fixture,parent)==data['fixture'] and data['parent']==parent.name,'test parent')
    need(disk_check(disks/(d.name+'.qcow2'),fixture)==data['disk'] and sha(scripts/'f13-archive.sh')==data['helper'],'CLI child')
    checks=text(d/'archive.txt')
    need('7-Zip 26.06 (x64)' in checks and 'F13_ARCHIVE_OK' in checks.splitlines() and 'Finished with result: success' in checks.splitlines(),'CLI result')
    need(checks.count('Everything is Ok')==(2 if choice=='keep' else 3),'CLI count')
    if choice=='keep':
        need(data['member']==baseline['member'] and data['zip']==baseline['zip'],'CLI keep')
    else:
        need(data['member']==hashlib.sha256(b'ZunoOS Windows workspace\r\n').hexdigest() and data['zip']!=baseline['zip'],'new archive')
print('All six boots and both independent Windows archive checks verified')
rescue=read(prev.prior/'rescue-check-1/verified.json')
need(rescue['exit_code']==0 and rescue['rescue_sha256']==source['rescue'],'prior rescue audit')
def link(key,file,caption):
    return f'[{caption}](<{dirs[key]}/{file}>)'
def value(choice,step,field):
    return f"{rows[choice+'-'+step][field]:.2f} s"
report=f"""# F13 · Guided 7-Zip uninstall and reinstallation

16 December 2026 · Signed ZunoOS 1.3.17 slot A · ARM64 QEMU 11.1.2 HVF · 2 vCPUs and 1 GiB per VM

**Passed.** Keep saved data preserved the original ZIP across uninstall, reinstallation and a cold boot. Delete saved data removed the workspace. Reinstalling recreated only the default welcome file. Both launcher icons disappeared during removal, returned after reinstall and launched 7-Zip 26.06 x64 after a cold boot.

## Desktop results

| Check | Keep saved data | Delete saved data |
|---|---|---|
| Cancel a pending deletion | App still registered, default returned to Keep | App still registered, default returned to Keep |
| Confirmed removal | {link('keep-remove','selected.png','Keep selected')} | {link('delete-remove','selected.png','Delete selected')} |
| Icon after refresh and reboot | Absent | Absent |
| Data immediately after removal | Original ZIP and welcome file | Workspace absent |
| Double-click reinstall through Files | {link('keep-reinstall','restored.png','Launcher restored')} | {link('delete-reinstall','restored.png','Launcher restored')} |
| Cold start after reinstall | {link('keep-cold','inside.png','Original journey.txt in zuno.zip')} | {link('delete-cold','workspace.png','Only welcome.txt')} |
| Windows 7-Zip operations | {link('keep-archive','archive.txt','Original ZIP tested and extracted')} | {link('delete-archive','archive.txt','New ZIP created, tested and extracted')} |

Each branch started from the same frozen F12 cold disk on Seagate. The host rechecked the F12 inventory, signed update and backing chain. Both branches used isolated copies. The original disk remained read-only. There was no manual removal of application files or adjustment of saved data during the six ordinary desktop boots.

The first session selected Delete and cancelled. The next review reset to Keep. The test confirmed the intended option and refreshed Apps. After shutdown, a new QEMU process checked that the icon was still absent. Files opened the original installer by double-click, and the new icon launched 7-Zip. A third ordinary start checked the launcher and workspace again. All six sessions confirmed A and shut down cleanly without an attached runtime package, file share or debug console.

## File verification

Read-only rescue inspection covered the baseline and all three checkpoints per branch. Both removals cleared the installed marker, 7z.exe and 7zFM.exe. Both reinstalls restored the expected 7zFM.exe digest. FEX + Wine and the installer in Files remained unchanged at every checkpoint. Both final A and B partitions matched F12.

The retained 200-byte archive passed CRC checks. Its only member matched the original 44 bytes. A separate instrumented child of each final disk ran Windows 7z.exe. The Keep child extracted the original journey.txt. The Delete child verified that only welcome.txt remained and created post-delete.zip from it. Extraction matched that new input byte for byte. The tests establish logical file removal in the guest. The original test data remains in the preserved baseline and snapshots.

| Item | SHA-256 |
|---|---|
| FEX + Wine | `{pin}` |
| Installer in Files | `{exe_pin}` |
| Reinstalled 7zFM.exe | `{fm}` |
| Retained zuno.zip | `{baseline['zip']}` |
| Original journey.txt | `{baseline['member']}` |
| New post-delete.zip | `{cli['delete']['zip']}` |

## Timing and scope

| Operation | Keep | Delete |
|---|---|---|
| Removal confirmation to completion | {value('keep','remove','remove_s')} | {value('delete','remove','remove_s')} |
| Files search through guided install | {value('keep','reinstall','install_s')} | {value('delete','reinstall','install_s')} |
| First launch after reinstall | {value('keep','reinstall','launch_s')} | {value('delete','reinstall','launch_s')} |
| Launch after cold boot | {value('keep','cold','launch_s')} | {value('delete','cold','launch_s')} |

The two branches ran concurrently. Times are single observations and include UI detection. Launch times exclude OS boot. The test covers 7-Zip’s Windows workspace. It does not establish how another app handles saved data.

The first two archive checks returned successful service exit codes, but terminal control sequences interrupted the words used by the host checker. The test helper now captures plain text before forwarding it. The original attempts are retained for diagnosis. Fresh children repeated both checks with the same success and hash requirements.

The known Wine menu-builder warning, firmware messages and systemd bpf-restrict-fs load warning recurred. No ordinary desktop boot showed a kernel panic, fallback or OOM kill. Automatic fsck requested write access to read-only rescue media and returned 8. The independent F8 read-only check for the same rescue image recorded 0. Signed system files are unchanged. Physical ARM64 testing remains pending.

[Checkpoint hashes](<{audit}/verified.json>) · [Source identity](<{logs}/source.json>) · [Private QEMU disks](<{disks}>)
"""
src=hd/'sources'
src.mkdir()
for path in sorted(scripts.glob('f13_*.py'))+[scripts/name for name in (
    'f13-archive.sh','f12_common.py','f10_common.py','f9-arm.py','f8-kit.py','fresh-apps-ui.py',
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
