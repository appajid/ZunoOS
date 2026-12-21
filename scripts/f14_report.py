from f14_common import *
import shutil,hashlib,re
v=read(hd/'verified.json')
need(v['source']==sha(hd/'build-3-preflight.json'),'preflight evidence')
r=v['readback']
which=v['check']
check=r[which]
old=read(hd.parent/'f8-r1/build-1/artifacts.json')['preview.squashfs']
need(old['sha256']==roots['A']['prefix_sha256'],'base image')
new=read(hd/'build-3-preflight.json')['artifacts']['preview.squashfs']
delta=(new['bytes']-old['bytes'])/1024
def link(folder,name,title):
    target=logs/folder/name
    need(target.is_file(),name)
    return f'[{title}](<{target}>)'
note=hashlib.sha256(b'zuno f14 saved note').hexdigest()
parallel=read(hd/'parallel.json')
timings=' and '.join(f"{entry['record']['editor_s']:.2f} s" for entry in parallel['rows'].values())
report=f"""# F14 · Notepad++ and 7-Zip on ARM64

16 December 2026 · QEMU 11.1.2 with HVF · 2 vCPUs · 1 GiB per guest

**Passed on the unsigned development preview.** Files installed Notepad++ 8.9.9.1 x64 from the approved portable executable. Both launcher icons worked. Notepad++ reopened its saved line after power-off. 7-Zip 26.06 x64 opened the original archive while the editor was running.

## What was verified

| Check | Evidence |
|---|---|
| Baseline | F13 Keep Data disk, existing runtime and 7-Zip archive verified before setup. The editor workspace was absent. |
| Refusal | A same-size executable with its first byte changed was {link('install-4','refusal.png','refused by Files')}. The log contains one confirmation for the approved copy. |
| Guided install | Double-click in Files, {link('install-4','installer-review.png','review')}, install, then {link('install-4','launcher.png','Show in Apps')}. The worker independently verified its staged copy and checked the installed file on launch. |
| Save | Launched via the new icon, typed “zuno f14 saved note” and {link('save-4','saved.png','saved with Ctrl+S')}. |
| Cold boot | New QEMU process and ordinary login. The {link('cold-4','opened.png','reopened line')} matched the original text region pixel for pixel, excluding the blinking caret. |
| Concurrent use | A separate diagnostic boot from the saved disk recorded {link(which,'processes.txt','both processes')}, {link(which,'inside.png','journey.txt inside zuno.zip')} and the {link(which,'editor-back.png','editor after closing 7-Zip')}. The boot configuration was restored before testing. |
| Reverse order | A separate ordinary boot opened the ZIP first. The editor {link('cold-7','opened.png','reopened the saved line')} and {link('cold-7','zip-back.png','7-Zip remained open')} after closing the editor. |
| Identity | {link(which,'files.txt','Guest file hashes')} matched the expected 19-byte text, original archive and both Windows binaries. The diagnostic guest reported zero OOM kills. |

## Cost

During the diagnostic run, the guest reported 154.5 MiB available with both apps open. The editor process showed 126.8 MiB resident and the file manager 74.4 MiB. This is a single sample. The figures include shared pages and exclude helper processes.

The compressed system image grew by {delta:.0f} KiB. The user supplies the 8.20 MiB executable separately. The editor’s own Wine workspace occupied {check['editor_kib']/1024:.1f} MiB on disk after saving. Both apps reused the existing optional runtime. Setup linked 676 matching Wine files to read-only originals.

The guided install took {r['install-4']['install_flow_s']:.2f} s from Files navigation through returning to Apps. The first measured editor launch took {r['save-4']['editor_s']:.2f} s and the ordinary cold-boot relaunch took {r['cold-4']['editor_s']:.2f} s. With 7-Zip open first, the editor took {r['cold-7']['editor_s']:.2f} s. With the editor open first, 7-Zip took {check['zip_s']:.2f} s. These are individual observations including screenshot detection, excluding OS boot. Two more guests repeated the 7-Zip-first workflow concurrently. Both reopened the correct note and returned to the original ZIP. Their editor launch times were {timings}. [Parallel checks](<{hd}/parallel.json>)

## Boundaries

Build 3 was derived from signed 1.3.17 slot A. Its changed root is unsigned and retains the inherited version label. The signed parent and original slot B are unchanged. No update, release or physical ARM64 qualification is claimed. The test covered one hash-pinned portable executable and a local note in the editor workspace. General installers, editor uninstall, upgrades, network features and native file sharing remain untested here. The apps use separate Wine workspaces. Both services run as UID 992 without effective Linux capabilities. The Administrator label in Wine refers to the emulated Windows environment. Both apps share a Linux account.

## Issues and fixes

The first build displayed obsolete drive D guidance. Build 2 points to the actual workspace. The first negative-control run stalled because the test retained the Files search. The repeated run cleared the filter and started from the same prepared disk.

In build 2, opening 7-Zip second produced an FEX server connection failure. The editor now uses a private HOME, XDG data and XDG configuration in its own Wine workspace. A diagnostic override first demonstrated the fix. Build 3 included it directly, and the verification guest checked the installed script digest and absence of the override. The exact internal lock mechanism was not examined.

In the first reverse-order run the editor remained visible after the close shortcut. A second attempt under concurrent guest load timed out with a partially painted editor after 12 screenshot polls. The test now allows up to 45 polls for a complete toolbar, focuses the editor before closing it and waits for the window to clear. The first successful reverse-order retry ran alone. Startup time under concurrent guest load remains variable.

Wine logged setup, RPC, disabled menu-builder and missing GnuTLS diagnostics. Rescue logged its read-only automatic filesystem check warning. None blocked the local file checks.

## SHA-256

| Artifact | Digest |
|---|---|
| Preview root | `{new['sha256']}` |
| Editor executable | `{editor_sha}` |
| Saved note | `{note}` |
| Original zuno.zip | `{baseline['zip']}` |

[Build and baseline](<{hd}/build-3-preflight.json>) · [Verified checkpoints](<{hd}/verified.json>) · [Test disks](<{disks}>)
"""
# Keep source snapshots for the tested build. Never include test credentials or private keys.
inputs=read(hd/'build-3/inputs.json')
paths=[scripts.parent/k for k in ['controls/src/fex_editor.rs','controls/src/main.rs','controls/src/windows_runtime.rs',
    'hardware-native/desktop.cpp','hardware-native/desktop.hpp','hardware-native/installer-file.hpp']]
paths+=list(scripts.glob('f14_*.py'))+list((scripts/'f14').glob('*'))+[scripts/'fresh-apps-ui.py']
for path in paths:
    if path.name.startswith('.'):continue
    rel=path.relative_to(scripts.parent)
    if str(rel) in inputs:need(sha(path)==inputs[str(rel)],'source mismatch')
    dest=hd/'sources'/rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():need(sha(path)==sha(dest),'existing snapshot')
    else:shutil.copyfile(path,dest)
keys=read(scripts.parent/'config/c2-credentials.local.json')['arm64']
for path in hd.rglob('*.log'):
    data=path.read_bytes()
    for key in keys.values():
        if isinstance(key,str) and len(key)>8:need(key.encode() not in data,'credential check '+path.name)
for path in [hd/'Verified-results.md',scripts.parent/'docs/F14-ARM64-Notepad-Plus-Plus.md']:
    if path.exists():need(path.read_text()==report,'existing report')
    else:
        with path.open('x') as f:f.write(report)
with (hd/'SHA256SUMS').open('x') as mf:
    for path in sorted(hd.rglob('*')):
        if path.is_file() and not path.name.startswith('.') and path!=hd/'SHA256SUMS':
            need(not path.is_symlink(),'unexpected symlink')
            print(sha(path),path.relative_to(hd),sep='  ',file=mf)
subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=hd,check=True)
print(len((hd/'SHA256SUMS').read_text().splitlines()),'verified',sha(hd/'SHA256SUMS'))
