"""Validate the two disk chains, screenshot evidence and saved files before recording F16."""
from f16_common import *
from f15_report import locate,shot,ref,archive,icon
import shutil
mode,num=sys.argv[1:]
disks,logs=paths(mode)
need(num.isdigit(),'audit')
audit=read(build/'audit-1/verified.json')
need(audit['manifest']==manifest==sha(build/'update-manifest.raucm'),'request')
need(audit['B']['prefix_sha256']==artifacts['preview.squashfs']['sha256'],'candidate')
data=read(logs/('audit-'+num)/'verified.json')
need(data['system']=={s:audit[s] for s in 'AB'},'root hashes')
def folder(phase):
    item,=logs.glob(phase+'-*/result.json')
    return item.parent
results={}
parents=dict(stage=None,updated='stage',rollback='updated',trial='stage',fallback='trial',clean='fallback',cold='clean')
if mode=='signed':parents['normal']='stage'
def line(parent,child):
    meta=json.loads(subprocess.check_output(['qemu-img','info','--output=json',child]))
    need(Path(meta['full-backing-filename'])==parent and not meta.get('snapshots') and not child.stat().st_mode&0o222,'lineage '+child.name)
for phase,previous in parents.items():
    d=folder(phase)
    row=read(d/'result.json')
    child=disks/(d.name+'.qcow2')
    parent=disks/(folder(previous).name+'.qcow2') if previous else (preview if mode=='preview' else first)
    if row.get('serial_fixture'):
        fixture=logs/row['fixture']
        inter=disks/(fixture.name+'.qcow2')
        info=read(fixture/'lineage.json')
        need(info['parent']==parent.name and disk_check(inter,parent)==info['disk'],'fixture')
        parent=inter
    line(parent,child)
    need(row['parent']==parent.name and row['mode']==mode and sha(child)==row['disk'],'evidence')
    results[phase]=row
    if phase in ('trial','clean'):continue
    trace=(d/'boot.log').read_text(errors='replace')
    s='B' if phase in ('updated','normal') else 'A'
    version='1.3.18' if s=='B' else '1.3.17'
    need((row['slot'],row['version'],row['vcpus'],row['ram'])==(s,version,2,1024**3),'profile')
    need(re.findall('GRUB_SELECT slot=([AB])',trace)==(['B','A'] if phase=='fallback' else [s]),'boot order')
    events=['GRUB_SELECT slot=B','HEALTH_FAILED slot=B version=1.3.18 reboot_for_bootloader_fallback=1','reboot: Restarting system'] if phase=='fallback' else []
    events+=['GRUB_SELECT slot='+s,'ZUNO_FEX_READY sha256='+pin,'CONFIRM_MARKED slot='+s,'HEALTHY slot='+s+' version='+version,'LOGIN_ACTIVE']
    if phase=='normal':
        need(not row['serial_fixture'] and 'debug-shell.service' not in trace and 'F16_SELECTED_' not in trace,'ordinary boot')
    if phase=='stage' and mode=='signed':
        events+=['ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1','INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY']
    else:
        events+=['ZUNO_F14 EDITOR_ICON','ZUNO_F15 LAUNCH','ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
        for tag in ('initial','closed'):icon(d,tag,True)
        need(locate(shot(d,'opened'),ref),'note')
        for box in ((129,262,187,274),(130,123,230,139)):
            need(locate(shot(d,'inside'),archive.crop(box)),'archive')
    ordered(trace,events+['reboot: Power down'])
    need(data['disks'][phase]==child.name,'disk name')
    snap=data['checkpoints'][phase]
    hashes=snap['hashes']
    need(snap['protected_files']==109 and hashes['member']==baseline['member'] and hashes['zuno-windows/prefix/drive_c/work/zuno.zip']==baseline['zip'] and hashes['zuno-windows/npp-prefix/drive_c/work/note.txt']==note,'saved files')
    need(hashes['zuno-runtime/fex-wine.squashfs']==pin and hashes['zuno-windows/npp-prefix/drive_c/editor/notepad++.exe']==editor_sha and hashes['zuno-windows/prefix/drive_c/7-Zip/7zFM.exe']==fm,'apps')
print('Verified desktop, rollback, fault, data and readback')
keys=read(scripts.parent/'config/c2-credentials.local.json')['arm64']
for directory in (logs,build):
    for log in directory.rglob('*.log'):
        raw=log.read_bytes()
        for secret in keys.values():
            if isinstance(secret,str) and len(secret)>8:need(secret.encode() not in raw,'credential in '+log.name)
def link(phase,tag,title):
    return f'[{title}](<{folder(phase)}/{tag}.png>)'
def row(phase,title):
    return f"| {title} | {results[phase]['slot']} · {results[phase]['version']} | {link(phase,'opened','Saved note')} | {link(phase,'inside','Archive contents')} |"
status=('Unsigned rehearsal. The preview was written directly to B on an isolated disk, then selected through RAUC. A Managed Alpha signature and the signed desktop picker run remain pending.' if mode=='preview' else 'Managed Alpha update from the desktop picker. The source is an unsigned F15 preview.')
retry=('The first launcher capture was taken while Apps still showed Working. Both icons appeared in the subsequent checkpoint. That initial trial was stopped before slot selection and is excluded. A second run reached both icons but QEMU timed out writing a duplicate capture. The test now waits for both icons, retains the ready frame and stages screenshots on HD2. The repeat starts from the second frozen pre-boot fixture. Slot A retried its boot confirmation once before succeeding. Host storage exhaustion interrupted the first final cold test before QEMU launched. The replacement uses Seagate for control pipes.' if mode=='preview' else '')
signed={}
if mode=='signed':
    import f16_kit as kit
    cms=hd/'public-signatures/arm64-update.cms'
    record=hd/'signed-bundle-verification.json'
    proof=read(record)
    need(proof['request_sha256']==sha(hd/'Offline-Signing/signing-request.json')=='4f545c0251cf77a7bfeb12ea24e560788f690c15fed1a24b309112945ccbdc66','signing request')
    need(proof['cms_sha256']==sha(cms) and proof['manifest_sha256']==manifest,'public evidence')
    trust=kit.trust()
    args=[kit.ssl,'cms','-verify','-binary','-inform','DER','-purpose','any','-x509_strict','-nointern','-no-CApath','-no-CAstore','-CAfile',trust/'ca.pem','-certfile',trust/'leaf.pem']
    raw=cms.read_bytes()
    doc=(build/'update-manifest.raucm').read_bytes()
    need(subprocess.check_output(args,input=raw)==doc and raw.count(doc)==1,'CMS content')
    altered=raw.replace(doc,doc.replace(b'version=1.3.18',b'version=1.3.19'))
    negative=subprocess.run(args,input=altered,capture_output=True)
    need(negative.returncode!=0 and b'content verify error' in negative.stderr.lower(),'altered content must fail verification')
    bundle=bulk/'media/managed-alpha.raucb'
    frozen(bundle,proof['bundle_sha256'])
    with bundle.open('rb') as f:
        need(f.seek(0,2)==proof['bundle_bytes'],'size')
        f.seek(-len(raw)-8,2)
        need(f.read()==raw+len(raw).to_bytes(8,'big'),'public CMS footer')
    signed=dict(proof,update_leaf_sha256=kit.leaf,altered_content_refused_on_host=True)
    status+=f"""

The enrolled update certificate passed the chain and revocation checks. The public CMS matched the reviewed ARM64 manifest. The ordinary first boot started directly from a copy of the staged disk, with no test console or installer attached. On the host, changing just the embedded version invalidated the signature. In the guest, the desktop picker submitted the update from A and the trust service verified the manifest and payload before staging B.

[Picker review](<{folder('stage')}/review.png>) · [Ready to reboot](<{folder('stage')}/installed.png>) · [Signed bundle record](<{record}>)

| Item | SHA-256 |
|---|---|
| Public CMS | {proof['cms_sha256']} |
| Update bundle | {proof['bundle_sha256']} |
| Enrolled update leaf | {kit.leaf} |
"""
report=f"""# ZunoOS F16 · ARM64 QEMU · {mode}

{status}

## Applications after each transition

| Boot | Slot and version | Notepad++ | 7-Zip |
|---|---|---|---|
{row('normal','Ordinary first boot')+chr(10) if mode=='signed' else ''}{row('updated','Candidate before explicit rollback')}
{row('rollback','Explicit rollback')}
{row('fallback','Automatic fallback')}
{row('cold','Cold boot after removing test fault')}

In QEMU with HVF, 2 vCPUs and 1 GiB RAM, the same Notepad++ 8.9.9.1 and 7-Zip 26.06 launchers opened the original 19-byte note and the archive containing journey.txt. The test compared the text pixels to the saved note, the archive title and member name to the reference, and the files on disk to the original SHA-256 values. There was no app reinstallation or extra runtime media.

The build changed the version and milestone marker in the F15 system image. Slot A retains F15's 1.3.17 label. The candidate uses {artifacts['preview.squashfs']['bytes']:,} compressed bytes, the same size as F15. Rescue checked both system partitions, the bundle's verity tree and embedded root.

The manual branch used a temporary serial test console for RAUC slot selection, restoring the boot configuration before the selection. A separate child of the staged disk disabled the desktop service on B alone. The boot log recorded one failed B health check and a restart into A without manual selection. The next child restored the original boot configuration, preserved the bootloader's selection and cold-booted A again. Both recovery boots and the explicit rollback ran without a test console.

{retry}

Wine logged its disabled menu helper and missing GnuTLS. These checks cover local documents only. The read-only rescue boot logged a filesystem check warning because the boot volume was write-protected.

## File checks

Read-only rescue checked {len(data['checkpoints'])} frozen disks, covering staging, candidate boots, explicit rollback, automatic recovery and the final cold boot. The runtime, installers, executables, note and all 109 regular files in the 7-Zip application and work folders matched. The 200-byte archive passed CRC and the extracted 44-byte member matched byte for byte.

| Item | SHA-256 |
|---|---|
| Candidate root | {audit['B']['prefix_sha256']} |
| ARM64 update manifest | {manifest} |
| Original note | {note} |
| zuno.zip | {baseline['zip']} |
| journey.txt | {baseline['member']} |

[Readback](<{logs}/audit-{num}/verified.json>) · [Failure and recovery log](<{folder('fallback')}/boot.log>) · [Bundle audit](<{build}/audit-1/verified.json>) · [Test disks](<{disks}>)

This is a QEMU development test. Physical ARM64 remains pending. No release or publication is implied.
"""
dst=logs.parent
for p in list(scripts.glob('f16_*.py'))+[scripts/'f16/build.sh',scripts/'pack-dpkg-backup-update.sh',scripts/'fresh-apps-ui.py']:
    dest=dst/'sources'/p.relative_to(scripts.parent)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():need(sha(p)==sha(dest),'existing snapshot')
    else:shutil.copyfile(p,dest)
# HD2 is the report destination. A second copy is optional on constrained hosts.
destinations=[dst/'Verified-results.md']
if shutil.disk_usage(scripts.parent).free>2*1024**3:
    destinations.append(scripts.parent/('docs/F16-ARM64-'+mode+'.md'))
for dest in destinations:
    if dest.exists():need(dest.read_text()==report,'existing report')
    else:
        with dest.open('x') as stream:stream.write(report)
summary=dict(mode=mode,physical_arm64='pending',build=audit,boots=results,readback=data)
if signed:summary['signature']=signed
if (dst/'verified.json').exists():need(read(dst/'verified.json')==summary,'existing report')
else:save(dst/'verified.json',summary)
with (dst/'SHA256SUMS').open('x') as f:
    if signed:
        for p in (cms,record):
            need(not p.is_symlink(),'public file')
            print(sha(p),p.relative_to(hd),sep='  ',file=f)
    for directory in (build,dst,hd/'Offline-Signing'):
        for p in sorted(directory.rglob('*')):
            if p.is_file() and not p.name.startswith('.') and p!=dst/'SHA256SUMS':
                need(not p.is_symlink(),'unexpected symlink')
                print(sha(p),p.relative_to(hd),sep='  ',file=f)
subprocess.run(['shasum','-a','256','--quiet','-c',dst/'SHA256SUMS'],cwd=hd,check=True)
print('Verified',len((dst/'SHA256SUMS').read_text().splitlines()),sha(dst/'SHA256SUMS'))
