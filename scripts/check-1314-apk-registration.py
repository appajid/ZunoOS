"""Replay a failed Android installation and exercise registration on clean Android profiles."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import time

scripts = Path(__file__).resolve().parent
gate = runpy.run_path(str(scripts/'check-1314-fresh-apps.py'))
qa = gate['qa']
report = gate['out'].parent / 'apk-registration-r1'
bulk = gate['bulk'].with_name('ZunoOS-1314-apk-registration-r1')
require = gate['require']


def setup_candidate(guest, mode, helper):
    control = runpy.run_path(str(scripts/'check-1312-r2-pressure.py'))
    control['restore_boot'](guest)
    check = control['check']
    check(guest, 'test ! -e /state/zuno-apk-registry/notepad; test ! -d /state/zuno-android/user/waydroid/data/app; '
          'sha256sum /usr/lib/zunoos/android-app; mkdir /run/apk-test')
    # Only the test wrapper drops the acknowledgement. The actual Android install,
    # user-specific package lookup, digest verification and launch are unchanged.
    wrapper = b'''set -eu
timeout() {
    case "$*" in
        *"cmd package install -r --user 0 -S 2339700")
            result=$(command timeout "$@") || return $?
            test "$result" = Success || return 1
            echo ZUNO_QA_DROPPED_INSTALL_ACK >&2
            return 124 ;;
    esac
    command timeout "$@"
}
. /run/apk-test/helper
'''
    for name, data in [('helper',helper),('drop-ack',wrapper)]:
        code = base64.b64encode(data).decode()
        for start in range(0,len(code),1500):
            check(guest, f"echo {code[start:start+1500]} | base64 -d >> /run/apk-test/{name}")
        check(guest,f'echo "{hashlib.sha256(data).hexdigest()}  /run/apk-test/{name}" | sha256sum -c')
    entry = 'drop-ack' if mode=='lost-ack' else 'helper'
    check(guest, 'mkdir /run/systemd/system/zuno-apk@install.service.d; '
          f"printf '%s\\n' '[Service]' 'ExecStart=' 'ExecStart=/bin/sh /run/apk-test/{entry} install' "
          '> /run/systemd/system/zuno-apk@install.service.d/test.conf; systemctl daemon-reload; '
          'echo ZUNO_QA_INSTALLER_READY')


def run(arch, mode, label, cold_only):
    os.umask(0o077)
    directory = bulk / arch
    output = report / arch
    directory.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    retry = mode == 'retry'
    require(not retry or arch == 'amd64', 'Failed installation was on x86-64')
    slot, version = ('A', '1.3.10') if retry else ('B', '1.3.14')
    if retry:
        source = gate['bulk']/arch/'notepad-seed-1.qcow2'
    else:
        # This signed desktop-picker branch has the APK in Files and no prior Android session.
        stage = json.loads((gate['out']/arch/'mousepad-update.json').read_bytes())
        source = gate['bulk']/arch/(stage['label']+'.qcow2')
        require(not source.stat().st_mode & 0o222, 'Require a frozen updated disk')
    parent = label+'-base'
    fixture = directory/(parent+'.qcow2')
    require(cold_only or not fixture.exists(), 'Attempt label already used')
    candidate = mode in ('lost-ack','candidate')
    helper = (scripts.parent/'config/app-profiles/android-app').read_bytes()
    if cold_only:
        if candidate:
            require((output/label/'candidate.sha256').read_text().strip()==hashlib.sha256(helper).hexdigest(),
                    'Installer changed since the installation boot')
        require(not (directory/(label+'.qcow2')).stat().st_mode & 0o222, 'Unfinished installation')
    elif candidate:
        pressure = runpy.run_path(str(scripts/'check-1312-r2-pressure.py'))
        # Reuse a frozen console fixture only when its backing disk is identical.
        previous = directory/'fault-1-base.qcow2'
        if previous.is_file() and not previous.stat().st_mode & 0o222:
            chain = json.loads(subprocess.check_output(['qemu-img','info','--output=json',previous]))
            require(chain['full-backing-filename']==str(source),'Unexpected fixture source')
            parent = previous.stem
        else:
            pressure['prepare'](arch,directory,output/parent,source,gate['release'])
        def setup(guest):
            setup_candidate(guest,mode,helper)
    else:
        setup = None
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',source,fixture],check=True)
        fixture.chmod(0o400)
    note = 'maple river '+('east' if arch == 'arm64' else 'west')
    def install(ui):
        time.sleep(1)
        gate['apps'](ui)
        qa['launcher_icon'](ui,True,False,'before-install')
        ui.click(353,719)
        time.sleep(1)
        gate['compatibility'](ui,arch,'notepad','seed')
        # The editor can still show the typed text while Android queues its
        # post-save tutorial. Let the dialog claim focus before switching apps.
        time.sleep(5)
        def reading_view(text):
            if 'double-tap' in text or 'to edit a saved note' in text:
                qa['dismiss'](ui,'after-save')
                return False
            return note in text and 'close' not in text and len(text.split()) <= 10
        qa['observe'](ui,'saved-reading-view',reading_view,timeout=100)
    exercise = qa['desktop']['exercise']
    options = dict(location=(bulk,report),expected_slot=slot,expected_version=version,screenshot_dir=directory)
    if not cold_only:
        exercise(arch,'notepad',label,parent,'reboot',workflow=install,qa_serial_setup=setup,**options)
        if candidate:
            (output/label/'candidate.sha256').write_text(hashlib.sha256(helper).hexdigest()+'\n')
    log = (output/label/'boot.log').read_text(errors='replace')
    for marker in ('ZUNO_GUIDED INSTALLED','ZUNO_APK_INSTALLED','ZUNO_ANDROID_TABLET','ZUNO_APK_LAUNCHED'):
        require(marker in log, marker)
    if mode=='lost-ack':
        require(log.count('ZUNO_QA_DROPPED_INSTALL_ACK')==1 and 'ZUNO_APK_INSTALL_UNCONFIRMED rc=124' in log, 'Fault not exercised')
    print(arch, label, 'installed, launched and saved', flush=True)
    cold = label+'-cold'
    attempt = 1
    while (output/cold).exists():
        attempt += 1
        cold = f'{label}-cold-{attempt}'
    exercise(arch,'notepad',cold,label,'reboot',workflow=gate['retention']['app_workflow'](note),**options)
    (output/(label+'.json')).write_text(json.dumps(dict(mode=mode, slot=slot, version=version,
        arch=arch, source=str(source), note=note, cold_reopen=True, cold_label=cold,
        candidate_sha256=hashlib.sha256(helper).hexdigest() if candidate else None),indent=2)+'\n')
    print(arch, label, 'cold reopen passed', flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64'])
    parser.add_argument('mode',choices=['retry','fresh','lost-ack','candidate'])
    parser.add_argument('label')
    parser.add_argument('--cold-only',action='store_true')
    run(**vars(parser.parse_args()))
