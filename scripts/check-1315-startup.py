"""Replay the original fresh install and exercise signed slot A cold launches."""
import json
import configparser
import subprocess
import os
from pathlib import Path
import runpy
import sys
import time

scripts = Path(__file__).resolve().parent
fresh = runpy.run_path(str(scripts/'check-1315-android.py'))
work = fresh['reports']
bulk = fresh['bulk']
logs = work/'startup-reliability-r1'
disks = bulk/logs.name
sha, require = fresh['candidate']['sha'], fresh['require']


def setup(arch):
    require(arch in ('amd64','arm64'),'Architecture')
    require(bulk.is_dir() and work.is_dir() and bulk.resolve().parts[2]=='Seagate'
            and work.resolve().parts[2]=='Macintosh HD2', 'External disks')
    require(sha(work/'amd64/fresh-1/boot.log')=='cee4c047e6d5a658e6125df3f13fd1968f0febb4b2d3cc1df9bf7ede30d29966','Panic trace')
    for base in (logs,disks):
        (base/arch).mkdir(parents=True,exist_ok=True)


retry = runpy.run_path(str(scripts/'retry-signed-1315-notepad.py'))
read = retry['read']


def signed_boot(arch,label,serial):
    prev = retry['logs']
    require(sha(prev/'Evidence-SHA256SUMS')=='7d5ad1cbfcd37a30c9bde1f0ff65f7fdbb41bd5d8fd6e71a3018cfadd29d91ba','Retry identity')
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=prev,check=True)
    parent = retry['disks']/arch/'cold.qcow2'
    src = read(retry['recovery']/arch/'source.json')
    manifest = work/arch/'update-manifest.raucm'
    cfg = configparser.ConfigParser()
    cfg.read(manifest)
    root = read(prev/arch/'roots.json')['A']
    require(sha(manifest)==src['proof']['manifest_sha256'] and
            cfg['image.rootfs']['sha256']==root['prefix_sha256'] and
            sha(work/'public-signatures'/(arch+'-update.cms'))==src['proof']['cms_sha256'],'Signature inputs')
    note = read(prev/arch/'note-records.json')['cold']['note']
    dest = logs/arch/label
    def open_note(ui):
        original = ui.launch
        start = None
        def timed_launch():
            nonlocal start
            start = time.monotonic()
            original()
        ui.launch = timed_launch
        retry['retention']['app_workflow'](note)(ui)
        seconds = round(time.monotonic()-start,3)
        retry['write'](dest/'visible.json',dict(host_launch_to_reading_pane_s=seconds))
    fresh['qa']['desktop']['exercise'](arch,'notepad',label,str(parent.with_suffix('')),'reboot',
            location=(disks,logs),expected_slot='A',expected_version='1.3.15',serial_tcg=serial,
            workflow=open_note,screenshot_dir=disks/arch)
    child = disks/arch/(label+'.qcow2')
    retry['check_parent'](child,parent)
    trace = (dest/'boot.log').read_text(errors='replace')
    require(trace.count('GRUB_SELECT')==1 and 'CONFIRM_MARKED slot=A' in trace and
            'HEALTHY slot=A version=1.3.15' in trace and 'ZUNO_ANDROID_TABLET' in trace
            and 'ZUNO_APK_START task=install' not in trace and 'reboot: Power down' in trace,'Boot trace')
    retry['retention']['visible'](dest/'opened.png',note,(345,120,997,235))
    print(arch,label,'signed cold launch passed',flush=True)
    digest = retry['signed']['hash_root'](child,disks/arch,int(cfg['image.rootfs']['size']),'A')
    require(digest==root,'Signed root readback')
    retry['write'](dest/'verified.json',dict(root=digest,note=note,manifest=sha(manifest)))
    print(arch,label,'signed root matched',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    arch,label=sys.argv[1:]
    setup(arch)
    if label in ('signed-1','signed-2','signed-default'):
        signed_boot(arch,label,arch=='amd64' and label=='signed-1')
    else:
        require(label in ('baseline','serial-1','serial-2','native-1'),'Unknown case')
        fresh['run'](arch,label,location=(disks,logs),guest_options=dict(serial_tcg=label.startswith('serial-')))
