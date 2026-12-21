import runpy,re,sys,time,hashlib
from test_desktop import chord
from f14_common import *
label,prev=sys.argv[1:]
need(all(re.fullmatch('[a-z]+-[0-9]+',v) for v in (label,prev)),'name')
phase=label.split('-')[0]
if phase=='trial':phase='check'
need(phase in ('install','save','cold','check'),'phase')
parent=last(prev)
out=logs/label
result=dict(parent=str(parent))
desktop=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
def home(ui):
    ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(353,719))
def apps(ui):
    ui.event('ZUNO_DESKTOP PAGE id=4',lambda:ui.click(613,719))
    time.sleep(1)
def flow(ui):
    q=ui.q
    args=ui.guest.process.args
    need('-virtfs' not in args and args[args.index('-accel')+1]=='hvf','profile')
    result.update(qemu=q.version,vcpus=len(q.execute('query-cpus-fast')),ram=q.execute('query-memory-size-summary')['base-memory'],unlocks=ui.guest.unlock_count)
    need((result['vcpus'],result['ram'],result['unlocks'])==(2,1024**3,1),'guest resources')
    if label.startswith('trial-'):
        import base64
        script=base64.b64encode((scripts/'f14/editor').read_bytes()).decode()
        command(ui.guest,'umask 022; echo '+script+' | base64 -d >/run/f14-pilot; chmod 555 /run/f14-pilot; mkdir -p /run/systemd/system/zuno-npp@launch.service.d; '
                'printf "[Service]\\nExecStart=\\nExecStart=/bin/sh /run/f14-pilot launch\\n" >/run/systemd/system/zuno-npp@launch.service.d/override.conf; systemctl daemon-reload')
    apps(ui)
    ui.snap('initial')
    if phase=='install':
        ui.event('ZUNO_DESKTOP PAGE id=1',lambda:ui.click(405,719))
        chord(q,'ctrl','f')
        ui.type_text('altered')
        ui.guest.wait('matches=1')
        q.key('ret')
        ui.event('ZUNO_GUIDED UNSUPPORTED',ui.double,12)
        ui.snap('refusal')
        chord(q,'ctrl','f')
        ui.event('ZUNO_M102 SEARCH bytes=0',lambda:q.key('esc'),8)
        apps(ui)
        begin=time.monotonic()
        ui.install('npp')
        result['install_flow_s']=round(time.monotonic()-begin,2)
        time.sleep(1)
        ui.snap('launcher')
    else:
        exercise_apps(ui)
    home(ui)
def exercise_apps(ui):
    q=ui.q
    if phase=='cold':
        ui.launch()
        for i in range(22):
            t=ui.snap('zip'+str(i))
            if 'Test' in t and 'Extract' in t:break
            time.sleep(.5)
        else:raise RuntimeError('7-Zip toolbar')
        time.sleep(.8)
        q.key('z')
        time.sleep(.65)
        q.key('ret')
        time.sleep(1)
        ui.snap('inside')
        ui.event('FOCUS_ENTER',lambda:chord(q,'alt','tab'),12)
        ui.snap('switched')
    begin=time.monotonic()
    ui.event('ZUNO_F14 EDITOR_ICON',lambda:ui.click(248,340),10)
    ui.guest.wait('ZUNO_F14 LAUNCH',timeout=30)
    for i in range(45):
        tag='editor'+str(i)
        txt=ui.snap(tag)
        if 'Search' in txt and ('Encoding' in txt or 'Language' in txt):break
        time.sleep(.65)
    else:raise RuntimeError('editor toolbar')
    result.update(window=tag,editor_s=round(time.monotonic()-begin,2))
    time.sleep(.8)
    ui.snap('opened')
    if phase=='save':
        chord(q,'ctrl','a')
        ui.type_text('zuno f14 saved note')
        chord(q,'ctrl','s')
        time.sleep(1)
        ui.snap('saved')
    if phase=='check': simultaneous(ui)
    if phase=='cold':
        ui.click(385,191)
        time.sleep(.7)
    chord(q,'alt','f4')
    time.sleep(4)
    closed=ui.snap('closed')
    if phase=='cold':
        for n in range(12):
            if 'Language' not in closed and 'Encoding' not in closed:break
            time.sleep(.6)
            closed=ui.snap('closing'+str(n))
    if phase=='cold':
        if 'Stop editor' in closed:chord(q,'alt','tab')
        time.sleep(.8)
        t=ui.snap('zip-back')
        need('Extract' in t and 'Test' in t,'7-Zip still open')
        chord(q,'alt','f4')
        time.sleep(3)


def command(g,cmd):
    g.offset=g.log.stat().st_size
    marker=f'F14_DONE_{time.monotonic_ns()}'
    g.send(f'(set -e; {cmd}); echo F14_EXIT=$?; echo {marker}')
    trace=g.wait(marker,timeout=150).decode(errors='replace').replace(chr(13),'')
    need('F14_EXIT=0' in trace.splitlines(),'guest operation')
    return trace

def simultaneous(ui):
    q,g=ui.q,ui.guest
    ui.event('FOCUS_ENTER',lambda:chord(q,'alt','tab'),12)
    ui.snap('switched')
    if phase=='check' and not label.startswith('trial-'):
        digest=sha(scripts/'f14/editor')
        command(g,'test ! -e /run/f14-pilot; test ! -e /run/systemd/system/zuno-npp@launch.service.d/override.conf; '
                  f'echo "{digest}  /usr/lib/zunoos/f14-editor" | sha256sum -c -')
    begin=time.monotonic()
    ui.launch()
    for i in range(22):
        tag='zip'+str(i)
        t=ui.snap(tag)
        if 'Test' in t and 'Extract' in t:break
        time.sleep(.5)
    else:raise RuntimeError('7-Zip toolbar')
    result.update(zip_window=tag,zip_s=round(time.monotonic()-begin,2))
    time.sleep(.8)
    ui.snap('workspace')
    q.key('z')
    time.sleep(.65)
    q.key('ret')
    time.sleep(1)
    ui.snap('inside')
    data=command(g,'cd /state/zuno-windows; test ! -b /dev/vdb; test ! -e /run/zuno-7zip-inbox/npp.exe; '
        'sha256sum prefix/drive_c/work/zuno.zip prefix/drive_c/7-Zip/7zFM.exe npp-prefix/drive_c/work/note.txt npp-prefix/drive_c/editor/notepad++.exe; '
        'du -sk npp-prefix; grep MemAvailable /proc/meminfo; grep "^oom_kill 0$" /proc/vmstat')
    (out/'files.txt').write_text(data)
    for digest,name in ((fm,'prefix/drive_c/7-Zip/7zFM.exe'),(baseline['zip'],'prefix/drive_c/work/zuno.zip'),
            (editor_sha,'npp-prefix/drive_c/editor/notepad++.exe'),
            (hashlib.sha256(b'zuno f14 saved note').hexdigest(),'npp-prefix/drive_c/work/note.txt')):
        need(digest+'  '+name in data,name)
        result[name]=digest
    result['editor_kib']=int(re.search(r'^(\d+)\s+npp-prefix$',data,re.M)[1])
    processes=command(g,'for p in /proc/[0-9]*; do read -r name <"$p/comm" 2>/dev/null || continue; '
        'case "$name" in notepad++.exe|7zFM.exe) echo "$name $p"; grep -E "^(Uid|NoNewPrivs|CapEff|VmRSS):" "$p/status"; cat "$p/cgroup";; esac; done')
    (out/'processes.txt').write_text(processes)
    for name in ('notepad++.exe','7zFM.exe'):
        need(name+' /proc/' in processes,name+' process')
    need(len(re.findall(r'Uid:\s+992\s+992\s+992\s+992',processes))>=2 and processes.count('CapEff:\t0000000000000000')>=2,'guest UID')
    chord(q,'alt','f4')
    time.sleep(2)
    t=ui.snap('after-zip')
    if 'Stop editor' in t:
        chord(q,'alt','tab')
        time.sleep(.6)
    ui.snap('editor-back')

extra={}
if phase=='check':
    pressure=runpy.run_path(str(scripts/'check-1312-r2-pressure.py'))
    desktop=pressure['session']['desktop']
    fixture=label+'-fixture'
    def checked(image):
        need(image==rescue and not image.stat().st_mode&0o222,'rescue path')
        digest=sha(image)
        need(digest==source['rescue'],'rescue hash')
        return digest
    if label.startswith('trial-'):fixture='check-1-fixture'
    else:pressure['prepare']('arm64',disks,logs/fixture,parent,dict(package=rescue.parents[2],sha=checked))
    child=disks/(fixture+'.qcow2')
    result['fixture']=disk_check(child,parent)
    parent=child
    extra['qa_serial_setup']=pressure['restore_boot']

desktop['exercise']('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk,hd),workflow=flow,
                    expected_slot='A',expected_version='1.3.17',memory_mib=1024,**extra)
trace=(out/'boot.log').read_text(errors='replace')
need(re.findall('GRUB_SELECT slot=([AB])',trace)==['A'] and not re.search('HEALTH_FAILED|Kernel panic|Oops:|oom-kill:|EXT4-fs error|SQUASHFS error|ZUNO_FEX_IMPORTED',trace),'boot health')
events=['GRUB_SELECT slot=A','ZUNO_FEX_READY sha256='+pin,'CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.17','LOGIN_ACTIVE']
if phase=='install':
    events+=['ZUNO_GUIDED FILE_CLICK count=2','ZUNO_GUIDED REVIEW','ZUNO_GUIDED CONFIRMED','ZUNO_F14 INSTALLED','ZUNO_GUIDED INSTALLED']
else:
    events+=['ZUNO_F14 EDITOR_ICON','ZUNO_F14 LAUNCH']
ordered(trace,events+['reboot: Power down'])
result['disk']=disk_check(disks/(label+'.qcow2'),parent)
save(out/'result.json',result)
print('PASS',label,result,flush=True)
