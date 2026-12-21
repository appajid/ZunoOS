"""Cold desktop runs and fresh install reproductions on isolated signed B disks."""
from pathlib import Path
import json, os, re, runpy, subprocess, sys, time

scripts=Path(__file__).resolve().parent
retry=runpy.run_path(str(scripts/'retry-signed-1316-notepad.py'))
signed=retry['signed']
check=runpy.run_path(str(scripts/'check-1316-android.py'))
read, write, require, sha, work, bulk=(signed[k] for k in ('read','write','require','sha','work','bulk'))
logs, disks=work/'startup-stability-r1',bulk/'startup-stability-r1'
pin='0405e57dea30af79119f8b642cf6ce480224b896dd04e1a95ff12cba808a3c83'
media_pin='734072d3d3d798bc5c4cd3f1edbd901ed6a5503e1f49ddc203f9efb416161a68'

def evidence(root,expected):
    require(sha(root/'Evidence-SHA256SUMS')==expected,'Evidence pin')
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=root,check=True)

def setup(arch):
    require(arch in ('amd64','arm64') and bulk.resolve(strict=True)==Path('/Volumes/Seagate/ZunoOS-android-installer-1316-r1') and
        work.resolve(strict=True)==Path('/Volumes/Macintosh HD2/ZunoOS/build/android-installer-1316-r1'),'Storage or guest')
    evidence(retry['logs'],pin)
    runpy.run_path(str(scripts/'report-1316-automatic-rollback.py'))['verify_cms'](arch)
    require(signed['check_proof'](arch)==read(retry['logs']/arch/'continuity.json')['update'],'Signed bundle')
    for d in (disks,logs):
        (d/arch).mkdir(parents=True,exist_ok=True)
    return disks/arch,logs/arch

def inspect(arch,label,fresh=False):
    out=logs/arch/label
    trace=(out/'boot.log').read_text(errors='replace')
    fault=re.search(r'Kernel panic|Oops:|WARNING: CPU|\] BUG:|watchdog:.*lockup|general protection fault|'
                    r'Unable to handle kernel|rcu:.*stall|blocked for more than|oom-kill|out of memory|'
                    r'ZUNO_APK_(INSTALL_UNCONFIRMED|VERIFY_FAILED)',trace,re.I)
    require(not fault, f'{arch}/{label} fault {fault}')
    profile=read(out/'qemu-profile.json')
    require(profile['arch']==arch and profile['vcpus']==4 and profile['memory_mib']==4096 and
            profile['accel']==('tcg' if arch=='amd64' else 'hvf'),'QEMU configuration')
    for token in ('GRUB_SELECT slot=B','CONFIRM_MARKED slot=B','LOGIN_ACTIVE','ZUNO_GUIDED APK_ICON',
                  'ZUNO_APK_LAUNCHED','ZUNO_ANDROID_TABLET','reboot: Power down'):
        require(token in trace,token)
    require('debug-shell.service' not in trace and trace.count('ZUNO_ANDROID_TABLET')==1,'Ordinary desktop')
    times=check['fresh']['check_boot'](out/'boot.log',arch,fresh,'1.3.16')
    require(trace.count('ZUNO_APK_INSTALL_REQUEST')==trace.count('ZUNO_APK_INSTALL_RETURN rc=0')==
            trace.count('ZUNO_APK_INSTALLED')==int(fresh),'Install count')
    note=read(retry['logs']/arch/'note-records.json')['cold']['note']
    if not fresh:
        signed['retention']['visible'](out/'opened.png',note,(345,120,997,235))
    return times

def cold(arch,label):
    folder,out=disks/arch,logs/arch
    parent=retry['disks']/arch/'cold.qcow2'
    note=read(retry['logs']/arch/'note-records.json')['cold']['note']
    def start(ui):
        launch=ui.launch
        def timed():
            nonlocal begin
            begin=time.monotonic()
            launch()
        begin=None
        ui.launch=timed
        signed['app_workflow'](note)(ui)
        write(out/label/'reading.json',dict(visible_seconds=round(time.monotonic()-begin,3)))
    signed['desktop']['exercise'](arch,'notepad',label,str(parent.with_suffix('')),'reboot',
        location=(disks,logs),expected_slot='B',expected_version='1.3.16',workflow=start,screenshot_dir=folder)
    child=folder/(label+'.qcow2')
    retry['check_parent'](child,parent)
    times=inspect(arch,label)
    write(out/label/'result.json',times)
    print(arch,label,times,flush=True)

if __name__=='__main__':
    os.umask(0o077)
    arch=sys.argv[1]
    setup(arch)
    for label in sys.argv[2:]:
        require(label in ('cold1','cold2','cold3'),'Unknown test')
        cold(arch,label)
