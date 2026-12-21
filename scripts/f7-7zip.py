"""F7 QEMU lifecycle. Use a fresh label per attempt and a frozen successful parent."""
import hashlib, json, os, re, runpy, subprocess, sys, tempfile, time
from pathlib import Path
from test_desktop import chord
from PIL import Image

os.umask(0o077)
scripts=Path(__file__).resolve().parent
bulk=Path('/Volumes/Seagate/ZunoOS-f7-r1')
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f7-r1')
if not bulk.parent.is_mount() or not reports.parents[2].is_mount(): raise RuntimeError('Missing storage')
tempfile.tempdir=str(bulk)
p=runpy.run_path(str(scripts/'check-1313-pressure.py'))
pressure=p['pressure']
desktop=pressure['session']['desktop']
sha, read, require=p['sha'],p['read'],p['require']
build,label,phase,*ancestors=sys.argv[1:]
require(build.isdigit() and all(re.fullmatch('[a-z0-9-]+',s) for s in [label,*ancestors]),'labels')
require(phase in ('import','install','remove','absent','reinstall','restore','normal'),'phase')
folder=bulk/('build-'+build)
files=read(reports/f'build-{build}/artifacts.json')
pack=bulk.parent/'ZunoOS-f6-r1/build-1/artifacts/zuno-fex-wine-1-arm64.squashfs'
pin='99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba'
exe=bulk.parent/'ZunoOS-f5-r1/payload/7z2606-x64.exe'
exe_pin='9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec'
for root in (bulk,reports): (root/'arm64').mkdir(exist_ok=True)
out=reports/'arm64'/label
disk=bulk/'arm64'/(label+'.qcow2')
if phase=='import':
    require(not ancestors and sha(pack)==pin and sha(exe)==exe_pin,'provisioning inputs')
    parent=folder/'preview.qcow2'
    require(sha(parent)==files[parent.name]['sha256'],'preview')
    padded=bulk/(label+'.raw')
    with padded.open('xb') as f:
        f.write(exe.read_bytes())
        f.write(bytes(-f.tell()%512))
    prior={}
else:
    origin,=ancestors
    prior=read(out.parent/origin/'result.json')
    require(prior['phase'] in {'install':['import'],'remove':['install'],'absent':['remove'],'reinstall':['absent'],'restore':['reinstall'],'normal':['restore']}[phase],'phase order')
    parent=disk.parent/(origin+'.qcow2')
    require(prior['pack']==pin and prior['build']==build and sha(parent)==prior['disk'],'frozen parent')
result=dict(label=label,phase=phase,build=build,pack=pin,parent=parent.stem,version='1.3.16+F7-preview')
def vm(arch,disk,log,tmp,args,**kw):
    if phase in ('import','reinstall'):
        require(sha(pack)==pin,'F6 pack')
        for path,name in ([(pack,'runtime'),(padded,'installer')] if phase=='import' else [(pack,'runtime')]):
            args.extend(['-drive',f'file={path},format=raw,if=none,id={name},readonly=on',
                         '-device',f'virtio-blk-pci,drive={name},serial=zuno-fex-{name}'])
    guest=desktop['Guest'](arch,disk,log,tmp,args,**kw)
    argv=guest.process.args
    require('-virtfs' not in argv and not any('savevm' in str(a) for a in argv),'no shares')
    result['media']=[a for a in argv if isinstance(a,str) and 'serial=zuno-fex-' in a]
    result['accel']=argv[argv.index('-accel')+1]
    return guest

def cmd(g,script,timeout=90):
    g.offset=g.log.stat().st_size
    marker=f'F7_DONE_{time.monotonic_ns()}'
    g.send(f'(set -e; {script}); echo ZUNO_RC=$?; echo {marker}')
    data=g.wait(marker,timeout=timeout).decode(errors='replace').replace(chr(13),'')
    if 'ZUNO_RC=0' not in data: print(data[-600:],flush=True)
    require('ZUNO_RC=0' in data,script)
    return data

def setup(g):
    if phase=='restore':
        pressure['restore_boot'](g)
    else:
        g.send("stty -echo; echo F7_''CONSOLE_READY")
        g.wait('F7_CONSOLE_READY',timeout=60)
    cmd(g,'cat /usr/lib/zunoos/f7-preview; systemctl show zuno-fex -p ActiveState -p Result; systemctl is-active zuno-fex; id zuno-windows; df -k /state')
    if phase=='import':
        cmd(g,'test ! -e /run/zuno-fex/ready; test ! -e /state/zuno-runtime; test ! -e /state/zuno-windows; echo F7_UNUSED')
    elif phase in ('absent','reinstall'):
        cmd(g,'test ! -e /run/zuno-fex/ready; test ! -e /state/zuno-runtime/fex-wine.squashfs; echo F7_DISABLED')
    else:
        cmd(g,'test ! -b /dev/vdb; test -f /run/zuno-fex/ready; mountpoint -q /run/fex/root; grep -F " /run/fex/root squashfs ro," /proc/mounts; grep /dev/zram0 /proc/swaps; echo F7_LOCAL_ONLY')

drive='/state/zuno-windows/prefix/drive_c'
def workflow(ui):
    q,g=ui.q,ui.guest
    run=lambda s:cmd(g,s)
    result.update(qemu=q.version,vcpus=len(q.execute('query-cpus-fast')),ram=q.execute('query-memory-size-summary')['base-memory'])
    require(result['vcpus']==2 and result['ram']==1024**3,'profile')
    def icon(name,expected):
        time.sleep(.6)
        text=ui.snap(name)
        with Image.open(out/(name+'.png')) as im:
            colors=im.convert('RGB').crop((193,195,227,227)).getcolors(2000)
        n=sum(count for count,color in colors if max(abs(x-y) for x,y in zip(color,(36,84,148)))<=2)
        result[name]=n
        require((n>250)==expected,'icon '+name+' '+str(n))
        return text
    def apps():
        ui.event('ZUNO_DESKTOP PAGE id=4',lambda:ui.click(613,719))
    def home():
        ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(353,719))
    if phase in ('import','remove','absent','reinstall'):
        manage(ui,run,apps,home,icon)
        return
    app(ui,run,apps,home,icon)

def finish():
    exercise=desktop['exercise']
    exercise.__globals__['Guest']=vm
    print('Starting',label,flush=True)
    exercise('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk,reports),
             workflow=workflow,expected_version='1.3.16',expected_slot='B',memory_mib=1024,
             qa_serial_setup=None if phase=='normal' else setup)
    raw=(out/'boot.log').read_text(errors='replace')
    require('reboot: Power down' in raw and raw.count('GRUB_SELECT slot=')==1 and
            not any(err in raw for err in ('Kernel panic','Oops:','oom-kill:', 'HEALTH_FAILED','SQUASHFS error','EXT4-fs error','ZUNO_RC=1')), 'health')
    require(('ZUNO_FEX_ABSENT' if phase in ('import','absent','reinstall') else 'ZUNO_FEX_READY sha256='+pin) in raw,'automatic startup')
    if phase not in ('import','reinstall'): require(not result['media'],'no install media')
    subprocess.run(['qemu-img','check','-q',disk],check=True)
    meta=json.loads(subprocess.check_output(['qemu-img','info','--output=json',disk]))
    require(Path(meta['full-backing-filename'])==parent and not disk.stat().st_mode & 0o222,'child')
    result['disk']=sha(disk)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(label,'PASS',flush=True)

def archive(ui,run):
    import base64
    script=(scripts/'f6/archive-test.sh').read_bytes()
    result['qa_script']=hashlib.sha256(script).hexdigest()
    run('umask 022; echo '+base64.b64encode(script).decode()+' | base64 -d >/run/f7-archive-test; chmod 444 /run/f7-archive-test')
    command=('systemd-run --pipe --wait -p User=zuno-windows -p Group=65534 -p SupplementaryGroups=zuno-app '
             '-p WorkingDirectory=/state/zuno-windows -p PrivateNetwork=yes -p PrivateDevices=yes '
             '-p PrivateTmp=yes -p ProtectHome=yes -p ProtectSystem=strict -p UMask=0077 -p NoNewPrivileges=yes '
             '-p RuntimeDirectory=f7check -p ReadWritePaths=/state/zuno-windows -p MemoryHigh=384M -p MemoryMax=768M '
             '-p BindReadOnlyPaths=/run/fex/merged:/usr -p InaccessiblePaths="/state/zuno-user /state/identity /state/zuno-documents" '
             '/usr/bin/env -i HOME=/state/zuno-windows PATH=/run/fex/bin:/usr/bin:/bin XDG_RUNTIME_DIR=/run/f7check '
             'FEX_ROOTFS=/run/fex/root FEX_DISABLEL2CACHE=1 FEX_DYNAMICL1CACHE=1 WINEDEBUG=fixme-all '
             'WINEPREFIX=/state/zuno-windows/prefix WINEARCH=win64 WINEDLLOVERRIDES=mscoree,mshtml,winemenubuilder.exe=d '
             'LANG=C.UTF-8 /bin/bash /run/f7-archive-test '+phase)
    data=cmd(ui.guest,command,165)
    (out/'archive.txt').write_text(data)
    note=hashlib.sha256(b'F6 7-Zip on ARM64\r\nSaved across cold boots\r\n').hexdigest()
    name='journey.txt' if phase=='install' else 'verify-'+phase+'/journey.txt'
    require('F6_ARCHIVE_OK' in data and note+'  '+name in data,'member hash')
    result['zip']=re.search(r'([0-9a-f]{64})  work/zuno\.zip',data)[1]
    result['member']=note
    if phase!='install': require(result['zip']==prior['zip'] and result['member']==prior['member'],'cold archive hashes')
    run(f'cd {drive}; test ! -e journey.txt; test -f ../../.installed; echo "{result["zip"]}  work/zuno.zip" | sha256sum -c -; sync; echo F7_SAVED')

def app(ui,run,apps,home,icon):
    q=ui.q
    if phase=='install':
        run(f'test ! -e {drive}; test ! -f /state/zuno-windows/.installed; echo F7_NEW')
        apps()
        icon('before',False)
        start=time.monotonic()
        ui.install()
        result['install_workflow_s']=round(time.monotonic()-start,2)
        run('test "$(systemctl show zuno-windows@guided -p Result --value)" = success; test ! -e /run/zuno-7zip-inbox/installer.exe; echo F7_GUIDED_OK')
    else:
        apps()
    icon('launcher',True)
    if phase!='normal':
        data=run(f'cd {drive}; test -f ../../.installed; sha256sum 7-Zip/7zFM.exe; du -sk ..; test ! -L ../dosdevices/z:; echo F7_REGISTERED')
        require('a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931  7-Zip/7zFM.exe' in data,'7-Zip file')
        result['prefix_kib']=int(re.search(r'^(\d+)\s+\.\.$',data,re.M)[1])
        archive(ui,run)
    started=time.monotonic()
    ui.launch()
    if phase!='normal':
        run('for i in {1..110}; do for f in /proc/[0-9]*/comm; do read n < "$f" 2>/dev/null && test "$n" = 7zFM.exe && grep -q winewayland.drv "${f%/comm}/maps" && grep -Eq "^Uid:[[:space:]]+992[[:space:]]" "${f%/comm}/status" && { grep -E "^(Name|Uid):" "${f%/comm}/status"; echo F7_WAYLAND_OK; exit 0; }; done; sleep .5; done; exit 1')
    for i in range(12):
        text=ui.snap('opened'+str(i))
        if 'Extract' in text and 'Test' in text: break
        time.sleep(.5)
    else: raise RuntimeError('Window missing')
    result['launch_check_s']=round(time.monotonic()-started,2)
    result['window']='opened'+str(i)
    q.key('z')
    time.sleep(.6)
    q.key('ret')
    time.sleep(1)
    ui.snap('inside')
    chord(q,'alt','f4')
    if phase!='normal':
        run('for i in {1..100}; do systemctl is-active --quiet zuno-windows@launch || break; sleep .3; done; test "$(systemctl show zuno-windows@launch -p ActiveState --value)" = inactive; echo F7_CLOSED')
        run(f'cd {drive}; echo "{result["zip"]}  work/zuno.zip" | sha256sum -c -; grep "^oom_kill 0$" /proc/vmstat; grep MemAvailable /proc/meminfo; sync; echo F7_IDLE')
        (out/'services.txt').write_text(run('journalctl -b --no-pager -o cat -u "zuno-windows@*" -u zuno-fex | tail -44'))
    else:
        time.sleep(5)
    home()

def manage(ui,run,apps,home,icon):
    q=ui.q
    dest='/state/zuno-runtime/fex-wine.squashfs'
    def preserved():
        result.update(zip=prior['zip'],member=prior['member'])
        run(f'cd {drive}; test -f ../../.installed; test ! -e journey.txt; echo "{prior["zip"]}  work/zuno.zip" | sha256sum -c -; sha256sum work/zuno.zip 7-Zip/7zFM.exe; echo F7_DATA_OK')
    if phase=='import':
        run(f'test "$(cat /sys/block/vdc/serial)" = zuno-fex-installer; test ! -e /state/zuno-user/7z2606-x64.exe; head -c {exe.stat().st_size} /dev/vdc > /state/zuno-user/7z2606-x64.exe; cd /state/zuno-user; echo "{exe_pin}  7z2606-x64.exe" | sha256sum -c -; chown zuno 7z2606-x64.exe; chmod 600 7z2606-x64.exe; sync; echo F7_INPUT_READY')
    else:
        preserved()
    apps()
    text=icon('initial',phase=='remove')
    if phase!='remove':require('unavailable' in text.lower(),'absent runtime')
    home()
    ui.event('role=settings width=800 height=680 maximized=0 activated=1',lambda:chord(q,'ctrl','2'),25)
    text=ui.snap('settings')
    require('Windows' in text,'Settings entry')
    if phase=='reinstall':
        ui.event('maximized=1',lambda:q.key('f10'),12)
        ui.snap('maximized')
        show=lambda:ui.click(654,355)
    else:
        show=lambda:q.key('w')
    ui.event('ZUNO_F7_PANEL '+('active' if phase=='remove' else 'absent'),show,20)
    ui.snap('panel')
    primary=lambda:ui.click(343,377)
    ui.event('ZUNO_F7_REVIEW',primary,10)
    ui.snap('review')
    ui.event('ZUNO_F7_CANCEL',lambda:q.key('esc'),10)
    run(('test -f ' if phase=='remove' else 'test ! -e ')+dest+'; echo F7_CANCEL_OK')
    ui.event('ZUNO_F7_REVIEW',primary,10)
    start=time.monotonic()
    result['outcome']={'remove':'removed','absent':'unavailable'}.get(phase,'staged')
    ui.event('ZUNO_F7_PANEL '+result['outcome'],primary,45)
    result['change_s']=round(time.monotonic()-start,2)
    ui.snap('result')
    if phase in ('import','reinstall'):
        run(f'echo "{pin}  {dest}" | sha256sum -c -; echo F7_PACKAGE_OK')
    else:
        run(f'test ! -e {dest}; echo F7_PACKAGE_ABSENT')
    if phase!='import':preserved()
    ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(130,377),10)
    if phase=='remove':
        apps()
        icon('removed',False)
        home()
    run('grep "^oom_kill 0$" /proc/vmstat; sync; echo F7_SETTINGS_OK')

if __name__=='__main__': finish()
