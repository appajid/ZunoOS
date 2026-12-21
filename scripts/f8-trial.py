"""Exercise existing ARM64 7-Zip through both slots, without installing or attaching the pack."""
from pathlib import Path
import hashlib,json,os,re,runpy,subprocess,sys,tempfile,time
from PIL import Image
from test_desktop import chord
os.umask(0o077)
scripts=Path(__file__).resolve().parent
bulk=Path('/Volumes/Seagate/ZunoOS-f8-r1')
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f8-r1')
if not bulk.parent.is_mount() or not reports.parents[2].is_mount():raise RuntimeError('Storage')
tempfile.tempdir=str(bulk)
p=runpy.run_path(str(scripts/'check-1313-pressure.py'))
pressure=p['pressure']
desktop=pressure['session']['desktop']
sha,read,require=p['sha'],p['read'],p['require']
picker=runpy.run_path(str(scripts/'check-signed-1313-backups.py'))
root=runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']
mode,attempt=sys.argv[1:]
require(mode in ('preview','signed') and attempt.isdigit(),'mode and attempt')
audit=read(reports/'build-1/audit-1/verified.json')
require(audit['manifest']=='03c381ec08570f64bfa1b1a9838b0f7b09e97acd27ec539e2b367bd37d0f7b40','F8 identity')
pack='99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba'
prior=read(reports.parent/'f7-r1/arm64/restore-1/result.json')
require(prior['zip']=='0099e4efae0a9fa5e51e056b2952f97371a5935ddf1348e66ab9d5ee0ae68792' and prior['pack']==pack,'F7 identity')
pins,rel,package,_,_=p['prior']['retry']['rollback']['clean_1316_paths']()
require(sha(package/'release-index.json')==pins['index_pin'],'release pin')
rescue=package/'media/arm64/managed-alpha-rescue.img'
def stamp():
    stat=rescue.stat()
    return stat.st_dev,stat.st_ino,stat.st_mtime_ns,stat.st_ctime_ns,stat.st_size
original=stamp()
print('Checking frozen rescue image')
require(sha(rescue)==audit['rescue'] and stamp()==original and not rescue.stat().st_mode&0o222,'rescue readback')
def rescue_digest(path):
    require(path==rescue and stamp()==original,'rescue changed')
    return audit['rescue']
location=(bulk/(mode+'-'+attempt),reports/(mode+'-'+attempt))
disks,logs=[d/'arm64' for d in location]
for d in disks,logs:d.mkdir(parents=True)
source=bulk.parent/'ZunoOS-f7-r1/arm64/normal-1.qcow2'
if mode=='preview':
    source=bulk/'build-1/preview.qcow2'
    require(sha(source)==audit['preview'],'preview readback')
else:
    require(sha(source)=='ebbbad78d16fc7e0f17c5ec3c4e053d3a03f2d2c316bcce2e69fd59b5fd6d775','normal parent')
    media=bulk/'media'
    proof=read(reports/'signed-bundle-verification.json')
    require(proof['manifest_sha256']==audit['manifest'] and sha(media/'managed-alpha.raucb')==proof['bundle_sha256'],'media')
drive='/state/zuno-windows/prefix/drive_c'
def vm(arch,disk,log,tmp,args,**kw):
    g=desktop['Guest'](arch,disk,log,tmp,args,**kw)
    argv=g.process.args
    require(not any('zuno-fex-' in str(s) for s in argv) and argv[argv.index('-accel')+1]=='hvf','devices')
    require(('-virtfs' in argv)==(phase=='install-update'),'update share only')
    return g
def cmd(g,script,timeout=90):
    g.offset=g.log.stat().st_size
    marker=f'F8_DONE_{time.monotonic_ns()}'
    g.send(f'(set -e; {script}); echo ZUNO_RC=$?; echo {marker}')
    data=g.wait(marker,timeout=timeout).decode(errors='replace').replace(chr(13),'')
    if 'ZUNO_RC=0' not in data: print(data[-600:],flush=True)
    require('ZUNO_RC=0' in data,script)
    return data

def archive(ui,run):
    import base64
    script=(scripts/'f8/archive-test.sh').read_bytes()
    result['qa_script']=hashlib.sha256(script).hexdigest()
    run('umask 022; echo '+base64.b64encode(script).decode()+' | base64 -d >/run/f8-archive-test; chmod 444 /run/f8-archive-test')
    command=('systemd-run --pipe --wait -p User=zuno-windows -p Group=65534 -p SupplementaryGroups=zuno-app '
             '-p WorkingDirectory=/state/zuno-windows -p PrivateNetwork=yes -p PrivateDevices=yes '
             '-p PrivateTmp=yes -p ProtectHome=yes -p ProtectSystem=strict -p UMask=0077 -p NoNewPrivileges=yes '
             '-p RuntimeDirectory=f8check -p ReadWritePaths=/state/zuno-windows -p MemoryHigh=384M -p MemoryMax=768M '
             '-p BindReadOnlyPaths=/run/fex/merged:/usr -p InaccessiblePaths="/state/zuno-user /state/identity /state/zuno-documents" '
             '/usr/bin/env -i HOME=/state/zuno-windows PATH=/run/fex/bin:/usr/bin:/bin XDG_RUNTIME_DIR=/run/f8check '
             'FEX_ROOTFS=/run/fex/root FEX_DISABLEL2CACHE=1 FEX_DYNAMICL1CACHE=1 WINEDEBUG=fixme-all '
             'WINEPREFIX=/state/zuno-windows/prefix WINEARCH=win64 WINEDLLOVERRIDES=mscoree,mshtml,winemenubuilder.exe=d '
             'LANG=C.UTF-8 /bin/bash /run/f8-archive-test '+phase)
    data=cmd(ui.guest,command,165)
    (out/'archive.txt').write_text(data)
    note=hashlib.sha256(b'F6 7-Zip on ARM64\r\nSaved across cold boots\r\n').hexdigest()
    name='verify-'+phase+'/journey.txt'
    require('F8_ARCHIVE_OK' in data and note+'  '+name in data,'member hash')
    result['zip']=re.search(r'([0-9a-f]{64})  work/zuno\.zip',data)[1]
    result['member']=note
    require(result['zip']==prior['zip'] and result['member']==prior['member'],'cold archive hashes')
    run(f'cd {drive}; test ! -e journey.txt; test -f ../../.installed; echo "{result["zip"]}  work/zuno.zip" | sha256sum -c -; sync; echo F8_SAVED')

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
    apps()
    icon('launcher',True)
    if phase!='normal':
        data=run(f'cd {drive}; test -f ../../.installed; sha256sum 7-Zip/7zFM.exe; du -sk ..; test ! -L ../dosdevices/z:; echo F8_REGISTERED')
        require('a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931  7-Zip/7zFM.exe' in data,'7-Zip file')
        result['prefix_kib']=int(re.search(r'^(\d+)\s+\.\.$',data,re.M)[1])
        archive(ui,run)
    started=time.monotonic()
    ui.launch()
    if phase!='normal':
        run('for i in {1..110}; do for f in /proc/[0-9]*/comm; do read n < "$f" 2>/dev/null && test "$n" = 7zFM.exe && grep -q winewayland.drv "${f%/comm}/maps" && grep -Eq "^Uid:[[:space:]]+992[[:space:]]" "${f%/comm}/status" && { grep -E "^(Name|Uid):" "${f%/comm}/status"; echo F8_WAYLAND_OK; exit 0; }; done; sleep .5; done; exit 1')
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
        run('for i in {1..100}; do systemctl is-active --quiet zuno-windows@launch || break; sleep .3; done; test "$(systemctl show zuno-windows@launch -p ActiveState --value)" = inactive; echo F8_CLOSED')
        run(f'cd {drive}; echo "{result["zip"]}  work/zuno.zip" | sha256sum -c -; grep "^oom_kill 0$" /proc/vmstat; grep MemAvailable /proc/meminfo; sync; echo F8_IDLE')
        (out/'services.txt').write_text(run('journalctl -b --no-pager -o cat -u "zuno-windows@*" -u zuno-fex | tail -44'))
    else:
        time.sleep(5)
    home()

def match(im,template):
    # Find an identical glyph row at any placement, then compare the full text.
    w,h=template.size
    needle=template.tobytes()
    buf=im.tobytes()
    pos=-1
    while True:
        pos=buf.find(needle[7*w*3:8*w*3],pos+1)
        if pos<0: return False
        y,x=divmod(pos//3,im.width)
        if pos%3==0 and im.crop((x,y-7,x+w,y-7+h)).tobytes()==needle: return True
def setup(g):
    pressure['restore_boot'](g)
    marker='f8-preview' if slot=='A' else 'f7-preview'
    cmd(g,f'test -f /usr/lib/zunoos/{marker}; test ! -b /dev/vdb; test -f /run/zuno-fex/ready; systemctl is-active zuno-fex; grep -F " /run/fex/root squashfs ro," /proc/mounts; grep /dev/zram0 /proc/swaps; echo "{pack}  /state/zuno-runtime/fex-wine.squashfs" | sha256sum -c -; echo F8_LOCAL_OK')
def stage(ui):
    picker['identity'](ui,'1.3.16','B')
    picker['install_from_picker'](ui,proof)
def start(ui):
    if phase=='install-update':
        stage(ui)
        return
    workflow(ui)
    if (phase=='baseline' and mode=='preview') or phase=='updated':
        other='A' if slot=='B' else 'B'
        cmd(ui.guest,f'rauc status mark-active other; systemctl stop rauc.service; sync; grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER={other} {slot}"; echo F8_OTHER_READY')
def check():
    raw=(out/'boot.log').read_text(errors='replace')
    require(raw.count('GRUB_SELECT slot=')==1 and f'HEALTHY slot={slot} version={version}' in raw and 'LOGIN_ACTIVE' in raw and 'reboot: Power down' in raw,'boot')
    require(not re.search(r'ZUNO_RC=[1-9]|HEALTH_FAILED|Kernel panic|oom-kill:|Oops:|SQUASHFS error|EXT4-fs error|ZUNO_FEX_IMPORTED|ZUNO_GUIDED CONFIRMED|ZUNO_WINDOWS INSTALLED',raw),'health and no reinstall')
    require('ZUNO_FEX_READY sha256='+pack in raw,'activation')
    if phase=='install-update':
        require('ZUNO_TRUST VERIFIED manifest_sha256='+audit['manifest']+' payload_verity=1' in raw and 'INSTALL_WORKER_COMPLETE verified_exit=0' in raw and 'ZUNO_UPDATE_UI READY' in raw,'picker update')
    else:
        require('ZUNO_WINDOWS LAUNCH' in raw and 'ZUNO_GUIDED ICON' in raw,'icon launch')
        with Image.open(reports.parent/'f6-r1/arm64/install-1/inside.png') as ref,Image.open(out/'inside.png') as img:
            for box in ((129,262,187,274),(130,123,230,139)):
                require(match(img.convert('RGB'),ref.convert('RGB').crop(box)),'archive path and name')
        if phase!='normal':
            require(all(x in raw for x in ['F8_LOCAL_OK','F8_WAYLAND_OK','F8_CLOSED','F8_SAVED','oom_kill 0']),'app and memory')
            require((out/'archive.txt').read_text().count('Everything is Ok')==2,'test and extraction')
        else:
            require('debug-shell.service' not in raw and 'F8_DONE_' not in raw,'plain boot')
    subprocess.run(['qemu-img','check','-q',disk],check=True)
    meta=json.loads(subprocess.check_output(['qemu-img','info','--output=json',disk]))
    require(Path(meta['full-backing-filename'])==parent and not disk.stat().st_mode & 0o222,'child')
    result['disk']=sha(disk)
    with (out/'result.json').open('x') as f:json.dump(result,f,indent=2)
    print(phase,'PASS',result,flush=True)
exercise=desktop['exercise']
exercise.__globals__['Guest']=vm
for phase,slot in [('baseline','B'),('install-update','B'),('updated','A'),('restored','B'),('normal','B')]:
    if mode=='preview' and phase=='install-update':continue
    version='1.3.17' if slot=='A' else '1.3.16'
    print('Starting',mode,phase,slot,flush=True)
    parent=source
    if phase not in ('install-update','normal'):
        label=phase+'-fixture'
        pressure['prepare']('arm64',disks,logs/label,source,dict(package=package,sha=rescue_digest))
        parent=disks/(label+'.qcow2')
    disk=disks/(phase+'.qcow2')
    out=logs/phase
    result=dict(phase=phase,mode=mode,slot=slot,version=version,pack=pack)
    exercise('arm64','desktop',phase,str(parent.with_suffix('')),'reboot',location=location,
             workflow=start,expected_version=version,expected_slot=slot,memory_mib=1024,
             qa_serial_setup=None if phase in ('normal','install-update') else setup,
             update_folder=media if phase=='install-update' else None)
    check()
    source=disk
a=root(source,disks,411320320,'A')
b=root(source,disks,411320320,'B')
require(a['prefix_sha256']==audit['A']['prefix_sha256'] and b==audit['B'],'final slots')
with (logs/'roots.json').open('x') as f:json.dump(dict(A=a,B=b),f,indent=2)
print('PASS',mode,'both roots verified',flush=True)
