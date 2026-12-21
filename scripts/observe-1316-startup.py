"""Read scheduler event flags and pressure during a separate QA install on signed B."""
import base64,os,runpy,time,sys
from pathlib import Path
scripts=Path(__file__).resolve().parent
st=runpy.run_path(str(scripts/'stability-1316.py'))
support=runpy.run_path(str(scripts/'check-1312-r2-pressure.py'))
gate=st['signed']['gate']
arch='amd64'
sample=r'''set -eu
base=/sys/kernel/tracing
n=0
while test ! -e /run/done-watch; do
    read -r t unused < /proc/uptime
    state=
    for p in "$base" "$base"/instances/*; do
        if test -r "$p/events/sched/sched_wakeup/enable"; then
            read -r wake < "$p/events/sched/sched_wakeup/enable" || continue
            read -r sw < "$p/events/sched/sched_switch/enable" || continue
            state="$state ${p##*/}:$wake:$sw"
        fi
    done
    echo "TRACE_SAMPLE $t$state"
    n=$((n+1))
    sleep 0.2
done
echo "TRACE_FINISHED $n"
'''

def monitor(g):
    support['restore_boot'](g)
    data=base64.b64encode(sample.encode()).decode()
    support['check'](g, 'test -r /sys/kernel/tracing/events/sched/sched_wakeup/enable; '
        f'echo {data} | base64 -d >/run/watch.sh; '
        'sh /run/watch.sh </dev/null >/run/flags 2>&1 &')
    support['check'](g,'sleep 1; grep -q TRACE_SAMPLE /run/flags')

def install(ui):
    time.sleep(1)
    gate['apps'](ui)
    gate['qa']['launcher_icon'](ui,True,False,'before-install')
    ui.click(353,719)
    time.sleep(1)
    ui.install()
    gate['qa']['launcher_icon'](ui,True,True,'installed')
    ui.launch()
    support['check'](ui.guest,'touch /run/done-watch; sleep 2; grep -q TRACE_FINISHED /run/flags; cat /run/flags')
    gate['qa']['observe'](ui,'first-open',lambda t:'welcome to notepad' in t or 'no notes found' in t)

if __name__=='__main__':
    os.umask(0o077)
    folder,out=st['setup'](arch)
    parent=folder/'inputs.qcow2'
    st['retry']['check_parent'](parent,st['bulk']/'tester-tests'/arch/'first-B.qcow2')
    if not (folder/'monitor-base.qcow2').exists():
        support['prepare'](arch,folder,out/'monitor-base',parent,gate['release'])
    st['retry']['check_parent'](folder/'monitor-base.qcow2',parent)
    st['require']('reboot: Power down' in (out/'monitor-base/instrument.log').read_text(errors='replace'),'Preparation')
    name=sys.argv[1]
    st['require'](name in ('observe1','observe2'),'Unknown monitor run')
    st['signed']['desktop']['exercise'](arch,'notepad',name,'monitor-base','reboot',
        location=(st['disks'],st['logs']),workflow=install,expected_slot='B',expected_version='1.3.16',
        qa_serial_setup=monitor,screenshot_dir=folder)
    print(name,st['check']['fresh']['check_boot'](out/name/'boot.log',arch,True,'1.3.16'),flush=True)
