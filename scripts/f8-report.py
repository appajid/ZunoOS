"""Validate the completed lineage and archive one independent F8 evidence set."""
import json,os,sys,hashlib,re,shutil,subprocess
from pathlib import Path
os.umask(0o077)
scripts=Path(__file__).resolve().parent
bulk=Path('/Volumes/Seagate/ZunoOS-f8-r1')
hd=Path('/Volumes/Macintosh HD2/ZunoOS/build/f8-r1')
def need(ok,name):
    if not ok:raise ValueError(name)
def read(f):return json.loads(f.read_bytes())
def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
mode,attempt=sys.argv[1:]
need(mode in ('preview','signed') and attempt.isdigit() and bulk.parent.is_mount() and hd.parents[2].is_mount(),'paths')
folder=hd/(mode+'-'+attempt)
logs=folder/'arm64'
disks=bulk/folder.name/'arm64'
preview=mode=='preview'
audit=read(hd/'build-1/audit-1/verified.json')
roots=read(logs/'roots.json')
need(roots['A']['prefix_sha256']==audit['A']['prefix_sha256'] and roots['B']==audit['B'],'slot readback')
need(audit['manifest']==digest(hd/'Offline-Signing/arm64-update-manifest.raucm')=='03c381ec08570f64bfa1b1a9838b0f7b09e97acd27ec539e2b367bd37d0f7b40','kit manifest')
need(digest(hd/'Offline-Signing/SHA256SUMS')=='39250659221f7d13d192c755c6c1defabc4b0187c5fbc82ed729c00c24b3b28c','kit checksums')
subprocess.run(['shasum','-a','256','-c','SHA256SUMS'],cwd=hd/'Offline-Signing',check=True)
parent=bulk/'build-1/preview.qcow2' if preview else bulk.parent/'ZunoOS-f7-r1/arm64/normal-1.qcow2'
expected=read(hd.parent/'f7-r1/arm64/restore-1/result.json')
rows=[]
def child(path,parent,install):
    need(not path.stat().st_mode & 0o222,'immutable')
    info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',path]))
    need(Path(info['full-backing-filename'])==parent and not info.get('snapshots'),'disk chain')
    for block in json.loads(subprocess.check_output(['qemu-img','map','--output=json',path])):
        for slot,root in roots.items():
            if slot=='A' and install:continue
            need(block['depth'] or block['start']>=root['offset']+root['bytes'] or block['start']+block['length']<=root['offset'],'unexpected system partition write')
    return path
for phase,slot in [('baseline','B'),('install-update','B'),('updated','A'),('restored','B'),('normal','B')]:
    if preview and phase=='install-update':continue
    instrument=phase not in ('normal','install-update')
    if instrument:parent=child(disks/(phase+'-fixture.qcow2'),parent,False)
    path=logs/phase
    parent=child(disks/(phase+'.qcow2'),parent,phase=='install-update')
    row=read(path/'result.json')
    need(digest(parent)==row['disk'] and row['mode']==mode,'overlay digest and mode')
    text=(path/'boot.log').read_text(errors='replace')
    ver='1.3.17' if slot=='A' else '1.3.16'
    need('HEALTHY slot='+slot+' version='+ver in text and 'LOGIN_ACTIVE' in text and 'reboot: Power down' in text and text.count('GRUB_SELECT slot=')==1,phase)
    need('ZUNO_FEX_READY sha256='+expected['pack'] in text and not re.search('ZUNO_FEX_IMPORTED|ZUNO_GUIDED CONFIRMED|ZUNO_WINDOWS INSTALLED|Kernel panic|HEALTH_FAILED|oom-kill:|ZUNO_RC=[1-9]',text),'activation')
    if phase=='install-update':
        need('ZUNO_TRUST VERIFIED manifest_sha256='+audit['manifest']+' payload_verity=1' in text and 'ZUNO_UPDATE_UI READY' in text,'signed update')
        continue
    need(row['launcher']>250 and 'ZUNO_WINDOWS LAUNCH' in text and row['vcpus']==2 and row['ram']==2**30,'profile')
    if instrument:
        archive=(path/'archive.txt').read_text()
        need(archive.count('Everything is Ok')==2 and row['zip']==expected['zip'] and row['member']==expected['member'] and expected['member']+'  verify-'+phase+'/journey.txt' in archive and expected['zip']+'  work/zuno.zip' in archive and 'a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931  7-Zip/7zFM.exe' in archive and 'F8_LOCAL_OK' in text and 'F8_WAYLAND_OK' in text,'archive')
        if phase=='updated' or (phase=='baseline' and preview):need('ORDER='+('B A' if phase=='updated' else 'A B') in text,'RAUC selection')
    rows.append(f"| {phase} | {ver} {slot} | {row['launch_check_s']:.2f} s | "+('ZIP test, extraction, hashes and GUI' if instrument else 'GUI only, standard boot')+' |')
    print(phase,'OK')
if preview:
    scope='Pre-signing rehearsal passed. The builder placed the reviewed 1.3.17 system image directly in inactive slot A on a disposable child of the original F7 disk. RAUC selected the other slot for each transition. This run does not qualify the signed desktop installer. Its verification is a separate step after offline signing.'
else:
    proof=read(hd/'signed-bundle-verification.json')
    need(proof['cms_sha256']==digest(hd/'public-signatures/arm64-update.cms') and proof['manifest_sha256']==audit['manifest'] and proof['bundle_sha256']==digest(bulk/'media/managed-alpha.raucb'),'public proof')
    scope='Signed update rehearsal passed. A separate child of the original F7 disk used the desktop update picker. The guest verified the manifest and payload, installed 1.3.17 on A and booted it. RAUC selected the previous B slot for operator rollback. The public signature SHA-256 is `'+proof['cms_sha256']+'`.'
report=f"""# F8 · ARM64 Windows app persistence across an update and rollback

15 December 2026 · QEMU 11.1.2 HVF · 2 vCPUs · 1 GiB RAM · {folder.name}

{scope}

## 7-Zip 26.06 x64

| Cold boot | Version and slot | Launch check | Checks passed |
|---|---|---:|---|
{chr(10).join(rows)}

The original 1.3.16 F7 development disk is an unsigned derivative. Its final ordinary boot supplied the existing runtime, registration and archive. The 1.3.17 candidate changes the system version and preview marker while retaining the F7 integration and exact F6 package. No runtime, application installer or replacement ZIP was attached. The application boots ran without a shared host directory. Each launch check includes UI detection and text recognition, and excludes boot time.

The first three app checks used temporary guest instrumentation and restored the boot configuration. They checked the mounted read-only runtime, registration and binary, ran 7-Zip's archive test and extracted journey.txt in a new directory under the application account. The graphical Windows process used Wine Wayland as UID 992. The ZIP was checked again after exit. All four app boots showed the existing icon and the expected ZIP path and member name in 7-Zip. The last ordinary cold boot used screenshots and guest events only. No OOM kill or kernel panic was observed.

## SHA-256 readbacks

| Artifact | SHA-256 |
|---|---|
| Optional FEX + Wine, 233.04 MiB | `{expected['pack']}` |
| 7zFM.exe | `a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931` |
| zuno.zip, 200 bytes | `{expected['zip']}` |
| journey.txt, 44 bytes | `{expected['member']}` |
| Update manifest | `{audit['manifest']}` |
| 1.3.17 A image, 411,320,320 bytes | `{roots['A']['prefix_sha256']}` |
| Original B partition, 1 GiB | `{roots['B']['partition_sha256']}` |

The compressed system image is the same size as F7. Signed 1.3.16 rescue verified the verity tree and embedded root hash for the construction bundle. Its temporary construction signature is excluded from updater approval. The offline kit requests one ARM64 update signature. No signing keys are in the kit. A missing custody folder and mismatched request digest were refused in preflight.

During pre-signing, the first harness launch returned early when it saw an unfinished JSON report. The verifier now publishes its completed report by rename. Wine menu registration errors appeared in guest logs, but the ZunoOS launcher and tested app actions succeeded. Scope covers a deliberate rollback, one Windows application and QEMU only. Automatic failed-boot recovery and physical ARM64 remain untested in F8. No public release was made.

[ARM64 evidence](<{logs}/>) · [VM overlays](<{disks}/>) · [Offline packet](<{hd}/Offline-Signing/>)
"""
extra=[]
if not preview:
    report+=f"""
## Signed update evidence

The host verified the CMS against the enrolled update leaf and checked its certificate chain and revocation list. The desktop picker showed the update on B and the guest authenticated the reviewed manifest with payload verification enabled. It reported the inactive slot ready before shutdown.

- Signed bundle SHA-256 `{proof['bundle_sha256']}`
- [Picker confirmation](<{logs}/install-update/installed.png>)
- [7-Zip on 1.3.17](<{logs}/updated/inside.png>)
- [7-Zip after rollback and a normal cold boot](<{logs}/normal/inside.png>)
"""
    rescue_dir=hd/'rescue-check-1'
    if (rescue_dir/'verified.json').is_file():
        result=read(rescue_dir/'verified.json')
        trace=(rescue_dir/'check.log').read_text(errors='replace')
        need(result==dict(rescue_sha256=audit['rescue'],partition=3,mounted=False,read_only=True,check='e2fsck -fn',exit_code=0)
             and 'RESCUE_EXT4_UNMOUNTED_RO' in trace and 'Pass 5:' in trace and 'FS_RESULT=0' in trace.splitlines(),'rescue check')
        extra=[rescue_dir/'verified.json',rescue_dir/'check.log']
        report+=f"""
## Rescue filesystem warning

During test setup, automatic fsck requested write access to the read-only rescue disk and exited with status 8. This was the rescue image's own third partition. In a separate isolated ARM64 VM the same partition was attached unmounted and read-only. [The independent e2fsck -fn check](<{rescue_dir}/check.log>) completed all five passes and returned 0. No repair was necessary. The read-only boot warning may recur.
"""
src=folder/'sources'
src.mkdir()
for f in [*scripts.glob('f8-*.py'),*sorted((scripts/'f8').glob('*.sh')),scripts/'pack-dpkg-backup-update.sh',scripts/'f8/README.md']:
    target=src/f.relative_to(scripts)
    target.parent.mkdir(exist_ok=True)
    shutil.copyfile(f,target)
with (folder/'Verified-results.md').open('x') as f:f.write(report)
with (folder/'SHA256SUMS').open('x') as f:
    for directory in [folder,hd/'build-1',hd/'Offline-Signing']:
        for entry in sorted(directory.rglob('*')):
            if entry.is_file() and not entry.name.startswith('.') and entry!=folder/'SHA256SUMS':
                need(not entry.is_symlink(),'no symbolic links')
                print(digest(entry),entry.relative_to(hd),sep='  ',file=f)
    if not preview:
        for entry in (hd/'public-signatures/arm64-update.cms',hd/'signed-bundle-verification.json',*extra):
            print(digest(entry),entry.relative_to(hd),sep='  ',file=f)
subprocess.run(['shasum','-a','256','--quiet','-c',folder/'SHA256SUMS'],cwd=hd,check=True)
print(folder,digest(folder/'SHA256SUMS'))
