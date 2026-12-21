from f15_common import *
import hashlib,sys,shutil
from PIL import Image
def text(p):
    return p.read_text(errors='replace')
def shot(path,tag):
    with Image.open(path/(tag+'.png')) as im:return im.convert('RGB')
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
def panel(d,tag):
    im=shot(d,tag)
    return (im.crop((50,223,204,249)).tobytes(),im.crop((40,269,655,301)).tobytes())
def path(choice,step):
    result=selected_result(choice,step)
    return result.parent
def icon(d,tag,expected):
    im=shot(d,tag)
    for box,color,want in [((193,195,227,227),(36,84,148),True),((193,325,223,357),(26,125,74),expected)]:
        n=sum(n for n,c in im.crop(box).getcolors(2000) if max(abs(a-b) for a,b in zip(c,color))<=2)
        need(n>250 if want else n==0,'launcher state '+str(d)+tag)
ref=shot(prev.logs/'save-4','saved').crop((66,129,197,144))
need(hashlib.sha256(ref.tobytes()).hexdigest()==read(prev.hd/'verified.json')['text_pixels'],'F14 text')
archive=shot(hd.parent/'f6-r1/arm64/install-1','inside')
def verify_desktop():
    evidence={}
    for choice in choices:
        parent=preview()
        d=path(choice,'remove')
        default=panel(d,'default')
        changed=panel(d,'before-cancel')
        need('Remove Notepad++' in text(d/'default.txt') and 'available after reinstalling' in text(d/'default.txt'),'default Keep')
        need(all(x!=y for x,y in zip(default,changed)) and panel(d,'reopened')==default,'cancel reset')
        need(panel(d,'selected')==(default if choice=='keep' else changed),'choice')
        for tag,vis in [('initial',True),('cancelled',True),('removed',False),('refreshed',False)]:
            icon(d,tag,vis)
        for step in steps:
            key=choice+'-'+step
            d=path(choice,step)
            data=read(d/'result.json')
            disk=disks/(d.name+'.qcow2')
            need(data['parent']==str(parent) and disk_check(disk,parent)==data['disk'],'overlay '+key)
            parent=disk
            trace=text(d/'boot.log')
            need((data['vcpus'],data['ram'],data['unlocks'])==(2,1024**3,1),'resources')
            ordered(trace,['GRUB_SELECT slot=A','ZUNO_FEX_READY sha256='+pin,'HEALTHY slot=A version=1.3.17','LOGIN_ACTIVE','reboot: Power down'])
            need(not re.search('ZUNO_WINDOWS (INSTALLED|REMOVED)|debug-shell.service|HEALTH_FAILED|oom-kill:|Out of memory:|Kernel panic|Oops:|EXT4-fs error|SQUASHFS error|Failure to setup client',trace),'health '+key)
            if step=='remove':
                ordered(trace,['ZUNO_GUIDED REMOVE_REVIEW','ZUNO_GUIDED REMOVE_REVIEW','ZUNO_F15 REMOVED remove-'+choice,'ZUNO_GUIDED REMOVED'])
                need(trace.count('ZUNO_F15 REMOVED')==1,'single removal')
            else:
                icon(d,'initial',step=='cold')
                if step=='reinstall':
                    ordered(trace,['ZUNO_GUIDED FILE_CLICK count=2','ZUNO_GUIDED REVIEW','ZUNO_GUIDED CONFIRMED','/run/zuno-npp/verified.exe: OK','ZUNO_F15 INSTALLED','ZUNO_GUIDED INSTALLED'])
                    icon(d,'restored',True)
                ordered(trace,['ZUNO_F14 EDITOR_ICON','notepad++.exe: OK','ZUNO_F15 LAUNCH'])
                icon(d,'closed',True)
                length=re.search(r'length: (\d+)',text(d/'opened.txt'))
                need(length and int(length[1])==(19 if choice=='keep' else 0),'editor status bar '+key)
                view=shot(d,'opened')
                need(locate(view,ref)==(choice=='keep'),'original text visibility '+key)
                if step=='cold':
                    ordered(trace,['ZUNO_F15 LAUNCH','ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH'])
                    for box in ((129,262,187,274),(130,123,230,139)):
                        need(locate(shot(d,'inside'),archive.crop(box)),'ZIP path and member '+key)
            evidence[key]=data
    return evidence
def validate_readback(audit):
    report=read(audit/'verified.json')
    need(report['system']==preview_roots(),'root partitions')
    data=report['checkpoints']
    need(set(data)=={'baseline'}|{c+'-'+t for c in choices for t in steps},'seven checkpoints')
    for key,row in data.items():
        want='absent' if key=='delete-remove' else 'empty note' if key.startswith('delete-') else 'original note'
        need(row['workspace']==want and row['installed']==(not key.endswith('-remove')),'state '+key)
        need(row['hashes']['member']==baseline['member'] and row['hashes']['zuno-windows/prefix/drive_c/work/zuno.zip']==baseline['zip'],'archive')
        need(row['inventory']==sha(audit/'7zip-files.sha256'),'7-Zip inventory')
        need(report['disks'][key]==(preview().name if key=='baseline' else path(*key.split('-')).name+'.qcow2'),'checkpoint binding')
    return data['baseline']['protected_files']
def verify_guard():
    d=path('live','guard')
    record=read(d/'result.json')
    need(disk_check(disks/(d.name+'.qcow2'),preview())==record['disk'],'refusal overlay')
    trace=text(d/'boot.log')
    ordered(trace,['ZUNO_F15 LAUNCH','ZUNO_GUIDED REMOVE_REVIEW','ZUNO_DESKTOP CONTROL_REPLY ok=0','reboot: Power down'])
    need('ZUNO_F15 REMOVED' not in trace and 'ZUNO_GUIDED REMOVED' not in trace,'refused')
    need('Delete the entire Notepad++ workspace' in text(d/'refusal.txt'),'delete selected')
    icon(d,'retained',True)
    need(locate(shot(d,'returned'),ref),'return to live document')
    return record
def check_build():
    need(read(logs/'source.json')==check_base(),'source changed')
    data=read(hd/build/'artifacts.json')
    frozen(bulk/build/'artifacts/preview.squashfs',data['preview.squashfs']['sha256'])
    img=preview()
    need(Path(json.loads(subprocess.check_output(['qemu-img','info','--output=json',img]))['full-backing-filename'])==start,'parent')
    for rel,digest in read(hd/build/'inputs.json').items():
        p=bulk/build/'inputs'/rel
        need(sha(p)==digest,'build inputs '+rel)
        repo=scripts.parent/rel if '/' in rel else scripts/'f15'/rel
        need(sha(repo)==digest,'project input '+rel)
    return data['preview.squashfs']
def link(choice,step,image,title):
    target=path(choice,step)/(image+'.png')
    need(target.is_file(),'screenshot')
    return f'[{title}](<{target}>)'
def value(choice,step,field):
    return f"{results[choice+'-'+step][field]:.2f} s"
if __name__=='__main__':
    need(sys.argv[1].isdigit(),'audit')
    audit=logs/('audit-'+sys.argv[1])
    results=verify_desktop()
    guard=verify_guard()
    protected=validate_readback(audit)
    image=check_build()
    delta=(image['bytes']-read(prev.hd/'build-3/artifacts.json')['preview.squashfs']['bytes'])//1024
    print('Verified desktop, guard, rescue, and source',protected,delta)
    need('Close Notepad++' in text(path('live','guard')/'refusal.txt'),'visible refusal')
    evidence=read(audit/'verified.json')
    summary=dict(milestone='F15',profile='ARM64 QEMU HVF',signed=False,physical_arm64='pending',
        inherited_version='1.3.17',build=image,source=read(logs/'source.json'),controls_tests=12,
        desktop=results,live_refusal=guard,readback=evidence,audit=audit.name,
        screenshots={k:s.name for k,s in [(c+'-'+t,path(c,t)) for c in choices for t in steps]},
        retry='keep-cold-1 captured selection only. Repeated from the unchanged reinstall disk with archive readiness polling.')
    report=f"""# F15 · Guided Notepad++ removal and reinstall

**Passed on the unsigned ARM64 development preview in QEMU.** Physical ARM64 testing remains pending. The F14 parent descends from signed 1.3.17. This build retains that version label, changes slot A and leaves slot B intact. It has no new release signature.

## User experience

In Apps, choose **Remove editor** beside Notepad++ 8.9.9.1. Both branches first switched to Delete and cancelled. Both icons stayed visible. Reopening the confirmation restored the Keep default. Confirming either choice removed only the editor icon, including after leaving Apps and returning. After a separate boot, double-clicking npp.exe in Files and confirming setup restored the launcher. Each branch then launched the editor from its icon, shut down and repeated the launch after a cold boot.

| Choice | After removal | After guided reinstall | After cold boot |
|---|---|---|---|
| {link('keep','remove','selected','Keep saved data')} | Executable gone, workspace and 19-byte note retained | {link('keep','reinstall','opened','Original note')} | {link('keep','cold','opened','Original note')} |
| {link('delete','remove','selected','Delete saved data')} | Entire editor workspace absent | {link('delete','reinstall','opened','New empty note')} | {link('delete','cold','opened','Still empty')} |

The original text was “zuno f14 saved note”. The Keep checks matched the F14 text pixels and file SHA-256. Delete removed the private workspace, including its preferences. Reinstall created a zero-byte note. The source executable remained in Files. This tests logical deletion. Earlier VM snapshots still contain the test data.

**Open document protection.** An additional guest requested deletion while the editor was running. The desktop {link('live','guard','refusal','refused the request')}, kept both icons and {link('live','guard','returned','returned to the original document')}.

## 7-Zip protection

The editor service marks the separate 7-Zip workspace read-only. The control service routes only fixed actions, rejects unknown actions and checks the resulting state. Keep removes the editor executable and preserves existing support files on reinstall. Delete targets only the fixed editor workspace. Both applications still share a Linux service account.

Read-only rescue compared the baseline and three checkpoints per choice using read-only disk attachments, read-only encrypted mappings and mounts without journal replay. The same **{protected} regular files** in the 7-Zip program and work folders matched by path and SHA-256 at every checkpoint. The FEX + Wine runtime and both installer files matched too. The 200-byte archive passed CRC validation and contained only the expected 44-byte journey.txt, checked byte for byte. 7-Zip 26.06 opened the original archive after both cold boots, showing {link('keep','cold','inside','the member after Keep')} and {link('delete','cold','inside','the member after Delete')}. Both final system partition pairs matched the prepared roots.

## Measurements and checks

QEMU 11.1.2 with HVF, 2 vCPUs, 1 GiB RAM and separate Seagate overlays. All 12 controls tests passed. The selected desktop boots reached healthy slot A, logged in and powered down cleanly. No kernel panic, out-of-memory kill, filesystem error marker or FEX client setup failure appeared in those logs. The compressed preview root is {image['bytes']:,} bytes ({delta:+d} KiB versus F14).

| Choice | Confirm to removal | Files search through reinstall | Cold boot launcher click to editor toolbar |
|---|---:|---:|---:|
| Keep | {value('keep','remove','remove_s')} | {value('keep','reinstall','install_s')} | {value('keep','cold','launch_s')} |
| Delete | {value('delete','remove','remove_s')} | {value('delete','reinstall','install_s')} | {value('delete','cold','launch_s')} |

These are single observations including automation overhead and variable host load. Delete required a fresh Wine workspace. The initial Keep cold capture showed the archive selected before its contents appeared. The test now waits for the exact archive path and member text pixels. Keep was repeated from the same reinstall image and all seven checkpoints were audited again. The first capture and audit remain available.

Wine logged RPC, disabled menu-builder and missing GnuTLS diagnostics. The rescue filesystem check reported status 8 when it could not open its read-only boot partition for automatic repair. The data comparisons completed. Network functions, arbitrary installers, secure erasure and signed upgrade behavior are outside this test.

## SHA-256 and evidence

| Item | SHA-256 |
|---|---|
| Preview root | {image['sha256']} |
| Notepad++ executable | {editor_sha} |
| Saved note | {note} |
| zuno.zip | {baseline['zip']} |
| journey.txt | {baseline['member']} |

[Verification record](<{hd}/verified.json>) · [7-Zip inventory](<{audit}/7zip-files.sha256>) · [Rescue evidence](<{audit}/verified.json>) · [Build log](<{hd}/build-1/assembly.log>) · [Seagate overlays](<{disks}>)
"""
    keys=read(scripts.parent/'config/c2-credentials.local.json')['arm64']
    for logfile in hd.rglob('*.log'):
        data=logfile.read_bytes()
        for key in keys.values():
            if isinstance(key,str) and len(key)>8:need(key.encode() not in data,'credential check '+logfile.name)
    inputs=read(hd/build/'inputs.json')
    sources=[scripts.parent/name for name in ['controls/src/main.rs','controls/src/fex_editor.rs','controls/src/windows_runtime.rs',
        'hardware-native/desktop.cpp','hardware-native/desktop.hpp','hardware-native/installer-file.hpp']]
    sources+=list(scripts.glob('f15_*.py'))+list((scripts/'f15').glob('*'))+[scripts/'fresh-apps-ui.py']
    for src in sources:
        if src.name.startswith('.'):continue
        rel=src.relative_to(scripts.parent)
        if str(rel) in inputs:need(sha(src)==inputs[str(rel)],'source mismatch')
        dest=hd/'sources'/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists():need(sha(src)==sha(dest),'existing snapshot')
        else:shutil.copyfile(src,dest)
    if (hd/'verified.json').exists():need(read(hd/'verified.json')==summary,'existing summary')
    else:save(hd/'verified.json',summary)
    for dest in [hd/'Verified-results.md',scripts.parent/'docs/F15-ARM64-Notepad-Uninstall.md']:
        if dest.exists():need(dest.read_text()==report,'existing report')
        else:
            with dest.open('x') as f:f.write(report)
    with (hd/'SHA256SUMS').open('x') as mf:
        for artifact in sorted(hd.rglob('*')):
            if artifact.is_file() and not artifact.name.startswith('.') and artifact!=hd/'SHA256SUMS':
                need(not artifact.is_symlink(),'unexpected symlink')
                print(sha(artifact),artifact.relative_to(hd),sep='  ',file=mf)
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=hd,check=True)
    print(len((hd/'SHA256SUMS').read_text().splitlines()),'verified',sha(hd/'SHA256SUMS'))
