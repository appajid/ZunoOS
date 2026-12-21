"""Mixed I/O and memory under x86 TCG during signed Android installs."""
import base64,os,runpy,sys,time,shutil
from pathlib import Path
scripts=Path(__file__).resolve().parent
obs=runpy.run_path(str(scripts/'observe-1316-startup.py'))
st,control,gate=(obs[k] for k in ('st','support','gate'))
require,read,write,signed=(st[k] for k in ('require','read','write','signed'))
check=control['check']
arch='amd64'
name='kernel-load-1316-r1'
logs,bulk=st['work']/name,st['bulk']/name
folder,out=bulk/arch,logs/arch
base=st['disks']/arch/'monitor-base.qcow2'
note='maple river west'
pin='abe09fd0488148e13c17509e93ca9142f571ead644f14309b1a923e1ef1f79ef'
def setup():
    st['setup'](arch)
    st['evidence'](st['logs'],pin)
    st['retry']['check_parent'](base,base.parent/'inputs.qcow2')
    st['retry']['check_parent'](base.parent/'inputs.qcow2',st['bulk']/'tester-tests'/arch/'first-B.qcow2')
    require('reboot: Power down' in (st['logs']/arch/'monitor-base/instrument.log').read_text(errors='replace'),'Fixture')
    require(shutil.disk_usage(st['bulk']).free>6*2**30 and shutil.disk_usage(st['work']).free>12*2**20,'Free space')
    for d in (folder,out):
        d.mkdir(parents=True,exist_ok=True)
def launch_load(g):
    control['restore_boot'](g)
    src=scripts/'kernel-load-1316.sh'
    data=base64.b64encode(src.read_bytes()).decode()
    check(g,'mkdir /run/zuno-soak; cd /run/zuno-soak; touch payload')
    for i in range(0,len(data),1400):
        check(g,'cd /run/zuno-soak; echo '+data[i:i+1400]+' >>payload')
    check(g,'cd /run/zuno-soak; base64 -d payload >load.sh; echo "'+st['sha'](src)+'  load.sh" | sha256sum -c -; '
          '(sh load.sh || touch failed) </dev/null >worker.log 2>&1 &')
    check(g,'cd /run/zuno-soak; until test -s passes; do if test -e failed; then cat worker.log; exit 1; fi; sleep 1; done; head -1 passes; tail -1 samples')
    print('Load started',flush=True)
def finish(g):
    check(g,'cd /run/zuno-soak; until test -e duration; do if test -e failed; then cat worker.log; exit 1; fi; sleep 2; done',timeout=900)
    check(g,'cd /run/zuno-soak; touch stop; until test -e complete; do if test -e failed; then cat worker.log; exit 1; fi; sleep 1; done; cat samples passes; wc -l samples passes; echo SOAK_COMPLETE')
def exercise(ui):
    time.sleep(1)
    gate['apps'](ui)
    gate['qa']['launcher_icon'](ui,True,False,'before-install')
    ui.click(353,719)
    time.sleep(1)
    gate['compatibility'](ui,arch,'notepad','seed')
    print('Saved under load',flush=True)
    finish(ui.guest)
    gate['qa']['observe'](ui,'after-load',lambda t:note in t)
def trial(label):
    setup()
    require(label in ('load1','load2','load3','load4','load5','load6'),'Label')
    print(label,'verified inputs',flush=True)
    signed['desktop']['exercise'](arch,'notepad',label,str(base.with_suffix('')),'reboot',location=(bulk,logs),
             expected_slot='B',expected_version='1.3.16',qa_serial_setup=launch_load,workflow=exercise,screenshot_dir=folder)
    st['retry']['check_parent'](folder/(label+'.qcow2'),base)
    t=st['check']['fresh']['check_boot'](out/label/'boot.log',arch,True,'1.3.16')
    print(label,'finished',t,flush=True)
if __name__=='__main__':
    os.umask(0o077)
    for label in sys.argv[1:]:
        trial(label)
