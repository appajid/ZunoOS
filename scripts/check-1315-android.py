"""Install Notepad in a clean Android profile, then cold boot a child of the saved disk."""
import argparse
import configparser
import json
import os
from pathlib import Path
import re
import runpy
import time

scripts = Path(__file__).resolve().parent
candidate = runpy.run_path(str(scripts/'android-registration-candidate.py'))
gate, bulk, reports, version, require = (candidate[k] for k in ('gate','bulk','reports','version','require'))
qa = gate['qa']


def check_boot(log, arch, fresh, version=version):
    data = log.read_text(errors='replace')
    require(not any(m in data for m in ('Kernel panic', '] Oops:', 'Internal error: Oops',
            'HEALTH_FAILED', 'reboot: Restarting system')) and data.count('ZUNO_M9 GRUB_SELECT')==1,
            'Uninterrupted boot')
    require('ZUNO_M9 HEALTHY slot=B version='+version in data and 'reboot: Power down' in data, 'Boot or poweroff')
    require('startup deadline reached' not in data and 'did not finish starting Settings' not in data,'Android deadline')
    require('ZUNO_ANDROID_TABLET' in data, 'Tablet window')
    def stamp(marker):
        values = re.findall(r'^\[\s*([0-9.]+)\].*?'+re.escape(marker), data, re.M)
        require(len(values)==1, marker)
        return float(values[0])
    times = {}
    if fresh:
        require('ZUNO_GUIDED INSTALLED' in data, 'Icon publication')
        start = stamp('ZUNO_APK_START task=install')
        runtime = stamp('ZUNO_APK_RUNTIME_READY task=install')
        if arch=='amd64':
            require(start < stamp('ZUNO_ANDROID_INSTALL_SERVICES_READY') <= runtime, 'Targeted readiness')
        registered = stamp('ZUNO_APK_INSTALLED')
        require(start < runtime < registered and runtime-start<720, 'Installation timeline')
        times.update(ready_s=round(runtime-start,3),installed_s=round(registered-start,3))
    else:
        require('ZUNO_APK_START task=install' not in data,'Unexpected reinstall')
    launched = stamp('ZUNO_APK_START task=launch')
    ready = stamp('ZUNO_APK_RUNTIME_READY task=launch')
    opened = stamp('ZUNO_APK_LAUNCHED')
    require(launched < ready <= opened and ready-launched < 720,'Launch timeline')
    times['open_s'] = round(opened-launched,3)
    return times


def run(arch,label,cold_only=False, *, location=None, guest_options=None, initial_parent=None, setup=None, candidate_profile=None):
    profile = candidate_profile or candidate
    bulk, reports, version = (profile[k] for k in ("bulk", "reports", "version"))
    os.umask(0o077)
    disk_root, report_root = location or (bulk, reports)
    directory, output = disk_root/arch, report_root/arch
    note = 'maple river '+('east' if arch=='arm64' else 'west')
    def install(ui):
        time.sleep(1)
        gate['apps'](ui)
        qa['launcher_icon'](ui,True,False,'before-install')
        ui.click(353,719)
        time.sleep(1)
        start = time.time()
        gate['compatibility'](ui,arch,'notepad','seed')
        (ui.out/'workflow.json').write_text(json.dumps(dict(start=start,end=time.time()))+'\n')
        time.sleep(5)
        def reading(text):
            if 'double-tap' in text or 'to edit a saved note' in text:
                qa['dismiss'](ui,'after-save')
                return False
            return note in text and 'close' not in text and len(text.split()) <= 10
        qa['observe'](ui,'saved-reading-view',reading,timeout=100)
    exercise = qa['desktop']['exercise']
    opts = dict(location=(disk_root,report_root),expected_slot='B',expected_version=version,screenshot_dir=directory, **(guest_options or {}))
    if not cold_only:
        exercise(arch,'notepad',label,initial_parent or str(bulk/arch/'assemble/preview'),'reboot',workflow=install,qa_serial_setup=setup,**opts)
    install_times = check_boot(output/label/'boot.log',arch,True,version)
    print(arch,label,'installed and saved',install_times,flush=True)
    cold = label+'-cold'
    n = 1
    while (output/cold).exists():
        n += 1
        cold = f'{label}-cold-{n}'
    reopen = gate['retention']['app_workflow'](note)
    def cold_workflow(ui):
        # The first click can beat the launcher's input handoff after fade-in.
        if profile.get('wait_for_input'):
            # QEMU creates the tablet input seat on the first pointer event.
            # Prime it over empty wallpaper without pressing a button.
            qa['desktop']['move'](ui.q, 360, 340)
            ui.guest.wait('ZUNO_M8 INPUT_KEYMAP',timeout=30)
            ui.guest.wait('ZUNO_INPUT_REPLY ok=1',timeout=30)
            ui.guest.wait('ZUNO_M8 DRAW',timeout=30)
        reopen(ui)
    exercise(arch,'notepad',cold,label,'reboot',workflow=cold_workflow,**opts)
    cold_times = check_boot(output/cold/'boot.log',arch,False,version)
    gate['retention']['visible'](output/cold/'opened.png',note,(345,120,997,235))
    spec = configparser.ConfigParser()
    spec.read(reports/arch/'update-manifest.raucm')
    image = spec['image.rootfs']
    audit = runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))
    digest = audit['hash_root'](directory/(cold+'.qcow2'),directory,int(image['size']),'B')
    require(digest['prefix_sha256']==image['sha256'],'Rebooted root identity')
    record = dict(arch=arch,version=version,slot='B',note=note,install=install_times,cold=cold_times,
                  cold_label=cold,root=digest,workflow=json.loads((output/label/'workflow.json').read_bytes()))
    result = output/(label+'.json')
    if cold_only and candidate_profile and result.exists():
        result = output/(cold+'.json')
    result.write_text(json.dumps(record,indent=2)+'\n')
    print(arch,label,'cold reopen and slot B readback passed',cold_times,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64'])
    parser.add_argument('label')
    parser.add_argument('--cold-only',action='store_true')
    run(**vars(parser.parse_args()))
