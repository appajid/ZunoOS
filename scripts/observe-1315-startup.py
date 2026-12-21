"""Sample tracepoint state during Android startup on a disposable QA copy."""
import base64
import os
from pathlib import Path
import runpy
import time

scripts=Path(__file__).resolve().parent
case=runpy.run_path(str(scripts/'check-1315-startup.py'))
pressure=runpy.run_path(str(scripts/'check-1312-r2-pressure.py'))
gate=case['fresh']['gate']
arch='amd64'
out,folder=case['logs']/arch,case['disks']/arch
observer=r'''set -eu
p=/sys/kernel/tracing/events/sched/sched_wakeup/enable
prev=
while [ ! -e /run/observe-done ]; do
    read -r value < "$p"
    if [ "$value" != "$prev" ]; then
        read -r uptime idle < /proc/uptime
        echo "$uptime sched_wakeup=$value"
        prev=$value
    fi
    sleep .25
done
echo finished
'''


def monitor(guest):
    pressure['restore_boot'](guest)
    check=pressure['check']
    code=base64.b64encode(observer.encode()).decode()
    check(guest,'test -r /sys/kernel/tracing/events/sched/sched_wakeup/enable; '
          f'echo {code} | base64 -d >/run/observe.sh; '
          'sh /run/observe.sh </dev/null >/run/samples 2>&1 &')
    check(guest,'sleep 1; grep -q sched_wakeup /run/samples')


def first_screen(text):
    # The launcher behind the splash screen also contains the word Notepad.
    return 'welcome to notepad' in text or 'no notes found' in text


def install(ui):
    time.sleep(1)
    gate['apps'](ui)
    gate['qa']['launcher_icon'](ui,True,False,'before-install')
    ui.click(353,719)
    time.sleep(1)
    ui.install()
    gate['qa']['launcher_icon'](ui,True,True,'installed')
    ui.launch()
    pressure['check'](ui.guest,'touch /run/observe-done; sleep 1; grep -q finished /run/samples; cat /run/samples')
    gate['qa']['observe'](ui,'first-open',first_screen)


if __name__=='__main__':
    os.umask(0o077)
    case['setup'](arch)
    source=case['bulk']/arch/'assemble/preview.qcow2'
    base=folder/'observer-base.qcow2'
    if not base.exists():
        pressure['prepare'](arch,folder,out/'observer-base',source,gate['release'])
    case['retry']['check_parent'](base,source)
    case['require']('reboot: Power down' in (out/'observer-base/instrument.log').read_text(errors='replace'),'Incomplete fixture')
    gate['qa']['desktop']['exercise'](arch,'notepad','observer-2','observer-base','reboot',
        location=(case['disks'],case['logs']),expected_slot='B',expected_version='1.3.15',
        workflow=install,qa_serial_setup=monitor,screenshot_dir=folder)
