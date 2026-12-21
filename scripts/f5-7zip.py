"""Run the F5 guided installer on a clean 1.3.16 ARM64 QEMU child."""
import hashlib, json, os, re, runpy, subprocess, sys, tempfile, time
from pathlib import Path
from test_desktop import chord

os.umask(0o077)
scripts = Path(__file__).resolve().parent
src = Path('/Volumes/Seagate/ZunoOS-fex-wine-r1')
bulk = src.parent/'ZunoOS-f5-r1'
reports = Path('/Volumes/Macintosh HD2/ZunoOS/build/f5-r1')
kit = bulk/'payload'
if not all(Path(v).is_mount() for v in ('/Volumes/Seagate','/Volumes/Macintosh HD2')):
    raise RuntimeError('Missing storage')
p = runpy.run_path(str(scripts/'check-1313-pressure.py'))
pressure = p['pressure']
desktop = pressure['session']['desktop']
pins, rel, package, _, _ = p['prior']['retry']['rollback']['clean_1316_paths']()
sha, read, require = p['sha'], p['read'], p['require']
index, cms = package/'release-index.json', package/'release-index.cms'
require(sha(index)==pins['index_pin'] and sha(cms)==pins['cms_pin'], 'release pins')
bulk.mkdir(exist_ok=True)
tempfile.tempdir = str(bulk)
r = rel['r']
r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(), rel['trust'], rel['enrollment'])
inventory = package/'inventory/source-inventory.json'
require(sha(inventory)==read(index)['source_inventory_sha256'], 'inventory')
spec = read(inventory)['architectures']['arm64']
prior = read(reports.parent/'fex-wine-r1/arm64/slim1/result.json')
ref = prior['readback']
require(ref['prefix_sha256']==spec['root_sha256'] and prior['index']==sha(index),'signed target')
from PIL import Image
import shutil
parent=bulk.parent/'ZunoOS-1316-r1-pressure/arm64/fixture-1.qcow2'
require(sha(parent)=='59f6ab6cc13102f9620ce78a6221e654092595f1d5e2b7ebdf9341f28670ebff','fixture')
for path in [kit,bulk/'arm64',reports/'arm64']:
    path.mkdir(parents=True,exist_ok=True)
compiled=reports/'compiled-2'
subprocess.run(['shasum','-a','256','-c','SHA256SUMS'],check=True,cwd=compiled)
shared=bulk.parent/'ZunoOS-f4-r1/payload'
known=read(reports.parent/'f4-r1/arm64/recovery-3/result.json')['inputs']
inputs={}
for name in ['FEX','FEXServer','7z2606-x64.exe','zram.ko','memory.sh','wineserver64','compact.sh','libs.sh']:
    require(sha(shared/name)==known['payload/'+name],name)
    if not (kit/name).exists(): shutil.copyfile(shared/name,kit/name)
    inputs[name]=known['payload/'+name]
for name,path in {'zuno-shell':compiled/'zuno-shell','zuno-controls':compiled/'zuno-controls',
                  'fex-windows@.service':scripts.parent/'config/app-profiles/fex-windows@.service',
                  'windows-desktop':scripts/'windows-desktop.sh','setup.sh':scripts/'f5/setup.sh'}.items():
    shutil.copyfile(path,kit/name)
    inputs[name]=sha(path)
for name,h in inputs.items():
    require(sha(kit/name)==h and not (kit/name).is_symlink(),name)
(kit/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in inputs.items()))
require(set(kit.iterdir())=={kit/n for n in [*inputs,'SHA256SUMS']},'payload')
for name,pin in [('windows',known['windows.squashfs']),('root','c47e2aef841f7ff4ca6aed10e41e6deb976a176739b598315c27ddf99c199317')]:
    require(sha(src/(name+'.squashfs'))==pin,name)

def vm(arch,disk,log,tmp,args,**kw):
    for name in ('windows','root'):
        args.extend(['-drive',f'file={src}/{name}.squashfs,format=raw,if=none,id={name},readonly=on',
                     '-device',f'virtio-blk-pci,drive={name},serial=fex-{name}'])
    return desktop['Guest'](arch,disk,log,tmp,args,**kw)

def test(label):
    choice,trial=label.split('-')
    require(choice in ('keep','delete') and trial.isdigit(),'label')
    out=reports/'arm64'/label
    result=dict(label=label,choice=choice,inputs=inputs,version='1.3.16',index=sha(index),cms=sha(cms))
    def cmd(g,cmd,timeout=90):
        g.offset=g.log.stat().st_size
        marker=f'F5_DONE_{time.monotonic_ns()}'
        g.send(f'(set -e; {cmd}); echo ZUNO_RC=$?; echo {marker}')
        data=g.wait(marker,timeout=timeout).decode(errors='replace').replace(chr(13),'')
        if 'ZUNO_RC=0' not in data: print(data[-600:],flush=True)
        require('ZUNO_RC=0' in data,cmd)
        return data
    def setup(g):
        pressure['restore_boot'](g)
        cmd(g,'umask 022; mkdir -p /run/fex/{media,base,pack,root}; mount -t 9p -o ro,trans=virtio,version=9p2000.L zuno-updates /run/fex/media; cd /run/fex/media; sha256sum --quiet -c SHA256SUMS; test ! -e /state/zuno-windows/prefix; install -o zuno -m600 7z2606-x64.exe /state/zuno-user/7z2606-x64.exe; install -o zuno -m600 7z2606-x64.exe /state/zuno-user/changed.exe; printf X | dd of=/state/zuno-user/changed.exe bs=1 seek=200 conv=notrunc status=none; cat /proc/sys/kernel/random/boot_id; bash setup.sh')
        g.wait('GREETER_FRAME',timeout=70)
    def workflow(ui):
        g=ui.guest
        q=ui.q
        result.update(qemu=q.version,vcpus=len(q.execute('query-cpus-fast')),ram=q.execute('query-memory-size-summary')['base-memory'])
        require(result['vcpus']==2 and result['ram']==1024**3,'profile')
        run=lambda script:cmd(g,script)
        event,click=ui.event,ui.click
        def double():
            for x,y in [(0,0),(100,148)]:
                q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':k,'value':round(v*32767/limit)}} for k,v,limit in [('x',x,1023),('y',y,767)]]})
                time.sleep(.18)
            for down in (True,False,True,False):
                q.execute('input-send-event',{'events':[{'type':'btn','data':{'button':'left','down':down}}]})
                time.sleep(.105)
        def find(word):
            chord(q,'ctrl','f')
            event('matches=1',lambda:ui.type_text(word))
            q.key('ret')
        def icon(name,expected):
            ui.snap(name)
            with Image.open(out/(name+'.png')) as im:
                pixels=im.convert('RGB').crop((193,195,227,227)).getcolors(2000)
            n=sum(count for count,color in pixels if max(abs(x-y) for x,y in zip(color,(36,84,148)))<=2)
            result[name]=n
            require((n>250)==expected,name+' '+str(n))
        def apps():
            event('ZUNO_DESKTOP PAGE id=4',lambda:click(613,719))
            g.wait('ZUNO_M105 SNAPSHOT valid=1 status_request=1',timeout=40)
        state='/state/zuno-windows'
        drive=state+'/prefix/drive_c'
        absent=f'test ! -e {state}/.installed; test ! -e {drive}/7-Zip/7zFM.exe; test ! -e /run/zuno-7zip-inbox/installer.exe'
        try:
            run(absent+'; echo F5_CLEAN')
            apps()
            icon('before',False)
            event('ZUNO_DESKTOP PAGE id=1',lambda:click(405,719))
            find('changed')
            event('ZUNO_GUIDED UNSUPPORTED',double,12)
            run(absent+'; echo F5_TAMPER_REFUSED')
            chord(q,'ctrl','f')
            q.key('esc')
            find('7z2606')
            ui.snap('files')
            event('ZUNO_GUIDED REVIEW',double,12)
            ui.snap('review')
            click(282,263)
            run(absent+'; echo F5_CANCELLED')
            event('ZUNO_GUIDED REVIEW',double,12)
            started=time.monotonic()
            event('ZUNO_GUIDED CONFIRMED',lambda:click(112,260))
            # The service may exit successfully between marker and ActiveState reads.
            # Wait for the UI acknowledgement, then inspect the final state.
            g.wait('ZUNO_GUIDED INSTALLED',timeout=180)
            run('test -f /state/zuno-windows/.installed; test "$(systemctl show zuno-windows@guided -p Result --value)" = success')
            result['install_s']=round(time.monotonic()-started,2)
            ui.snap('installed')
            footprint=run(f'cd {drive}; test ! -e /run/zuno-7zip-inbox/installer.exe; test ! -e install/7z2606-x64.exe; test ! -L ../dosdevices/z:; sha256sum 7-Zip/7zFM.exe work/welcome.txt; du -sk ..; echo F5_INSTALLED')
            result['prefix_kib']=int(re.search(r'^(\d+)\s+\.\.$',footprint,re.M)[1])
            event('ZUNO_DESKTOP PAGE id=4',lambda:click(113,259))
            time.sleep(1)
            icon('launcher',True)
            started=time.monotonic()
            ui.launch()
            run('for i in {1..110}; do for f in /proc/[0-9]*/comm; do read n < "$f" 2>/dev/null && test "$n" = 7zFM.exe && grep -q winewayland.drv "${f%/comm}/maps" && grep -Eq "^Uid:[[:space:]]+992[[:space:]]" "${f%/comm}/status" && { grep -E "^(Name|Uid):" "${f%/comm}/status"; echo F5_WAYLAND_OK; exit 0; }; done; sleep .5; done; exit 1')
            for i in range(10):
                text=ui.snap('opened'+str(i))
                if 'Extract' in text and 'Test' in text: break
                time.sleep(.6)
            else: raise RuntimeError('7-Zip window missing')
            result['launch_check_s']=round(time.monotonic()-started,2)
            result['screen']='opened'+str(i)
            chord(q,'alt','f4')
            run('for i in {1..100}; do systemctl is-active --quiet zuno-windows@launch || break; sleep .3; done; test "$(systemctl show zuno-windows@launch -p ActiveState --value)" = inactive; echo F5_CLOSED')
            run(f"cd {drive}/work; test ! -e keep-me.txt; printf 'F5 workspace test' > keep-me.txt; chown 992:65534 keep-me.txt; sha256sum keep-me.txt")
            event('ZUNO_GUIDED REMOVE_REVIEW',lambda:click(540,210))
            if choice=='delete':click(310,235)
            ui.snap('remove')
            event('ZUNO_GUIDED REMOVED',lambda:click(280,330),timeout=135)
            run(absent+'; echo F5_REMOVED')
            icon('after',False)
            event('ZUNO_DESKTOP PAGE id=1',lambda:click(405,719))
            apps()
            icon('refreshed',False)
            work=drive+'/work'
            run((f'test ! -e {work}' if choice=='delete' else f'printf "ZunoOS Windows workspace\\r\\n" | cmp - {work}/welcome.txt; printf "F5 workspace test" | cmp - {work}/keep-me.txt')+f'; echo F5_DATA_{choice.upper()}')
            run('for f in /proc/[0-9]*/status; do if grep -q "^Uid:[[:space:]]*992[[:space:]]" "$f" 2>/dev/null; then exit 1; fi; done; echo F5_IDLE; grep "^oom_kill 0$" /proc/vmstat; grep MemAvailable /proc/meminfo')
            event('ZUNO_DESKTOP PAGE id=0',lambda:click(353,719))
        finally:
            detail=run('systemctl show zuno-windows@guided -p ConditionResult -p Result -p FragmentPath -p ExecCondition; journalctl -b --no-pager -o cat -u "zuno-windows@*" -u zuno-controls | tail -55; ls -ld /run/zuno-7zip-inbox /state/zuno-windows; systemctl --failed --no-pager')
            (out/'services.txt').write_text(detail)
    exercise=desktop['exercise']
    exercise.__globals__['Guest']=vm
    print('Starting',label,flush=True)
    exercise('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk,reports),workflow=workflow,
             expected_version='1.3.16',expected_slot='B',memory_mib=1024,qa_serial_setup=setup,update_folder=kit)
    trace=(out/'boot.log').read_text(errors='replace')
    require('reboot: Power down' in trace and trace.count('GRUB_SELECT slot=')==1 and
            not re.search(r'signal_generate: sig=9 .*comm=(7zFM|notepad)',trace) and
            not any(err in trace for err in ('Kernel panic','Oops:','oom-kill:', 'HEALTH_FAILED','SQUASHFS error','EXT4-fs error')), 'health')
    disk=bulk/'arm64'/(label+'.qcow2')
    subprocess.run(['qemu-img','check','-q',disk],check=True)
    meta=json.loads(subprocess.check_output(['qemu-img','info','--output=json',disk]))
    require(Path(meta['full-backing-filename'])==parent and not disk.stat().st_mode & 0o222,'child')
    blocks=json.loads(subprocess.check_output(['qemu-img','map','--output=json',disk]))
    require(all(b['depth']>0 or b['start']>=ref['offset']+ref['bytes'] or b['start']+b['length']<=ref['offset'] for b in blocks),'changed slot')
    result['slot_b_unchanged']=True
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(label,'PASS',flush=True)

failed=[]
for arg in sys.argv[1:]:
    try:
        test(arg)
    except Exception:
        import traceback
        print(traceback.format_exc(),flush=True)
        failed.append(arg)
if failed:
    raise SystemExit('Failed trials: '+str(failed))
