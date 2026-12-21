"""F4. Exercise Windows extraction recovery and concurrent editing in isolated ARM64 QEMU children."""
import hashlib, json, os, re, runpy, subprocess, sys, tempfile, time
from pathlib import Path
from test_desktop import chord

os.umask(0o077)
scripts = Path(__file__).resolve().parent
src = Path('/Volumes/Seagate/ZunoOS-fex-wine-r1')
bulk = src.parent/'ZunoOS-f4-r1'
reports = Path('/Volumes/Macintosh HD2/ZunoOS/build/f4-r1')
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
tempfile.tempdir = str(bulk)
r = rel['r']
r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(), rel['trust'], rel['enrollment'])
inventory = package/'inventory/source-inventory.json'
require(sha(inventory)==read(index)['source_inventory_sha256'], 'inventory')
spec = read(inventory)['architectures']['arm64']
prior = read(reports.parent/'fex-wine-r1/arm64/slim1/result.json')
ref = prior['readback']
require(ref['prefix_sha256']==spec['root_sha256'] and prior['index']==sha(index),'signed target')
parent = src/'arm64/cold2-fixture.qcow2'
require(sha(parent)=='bc547a613cfdececaf969f7b1b3c77f5a5a98113ec5e7a00a9f9b5495a77cad6','cold parent')
inputs = {k:v for k,v in prior['inputs'].items() if k!='root.squashfs'}
inputs.update({'payload/zram.ko':'05b8af1716133f7b9115a4a8a386caa752510faa01079e624bc983cb51dc99a0',
               'payload/memory.sh':sha(scripts/'f1/memory.sh')})
inputs['payload/wineserver64']='2ba03e3f87e1e7e55094147fd784e4d99b13d84b0f090a8cc13880bb52190a0d'
for name in ('archive.sh','stress.sh','extract.sh','reserve.sh','sink.sh'):
    inputs['payload/'+name]=sha(scripts/('f3' if name in ('reserve.sh','sink.sh') else 'f4')/name)
for size in (256,):
    data=read(reports/f'single{size}.json')
    inputs[f'payload/single{size}.zip']=data['sha256']
    expected=''.join(f'{v}  {n}\n' for n,v in data['members'].items())
    inputs[f'payload/single{size}.sha256']=hashlib.sha256(expected.encode()).hexdigest()
for k,v in inputs.items():
    path=(src if k=='windows.squashfs' else bulk)/k
    require(not path.is_symlink() and sha(path)==v,k)
require(set(kit.iterdir())=={bulk/k for k in inputs if k.startswith('payload/')}, 'Unexpected payload')

def vm(arch,disk,log,tmp,args,**kw):
    args.extend(['-drive',f'file={src}/windows.squashfs,format=raw,if=none,id=windows,readonly=on',
                 '-device','virtio-blk-pci,drive=windows,serial=fex-windows'])
    return desktop['Guest'](arch,disk,log,tmp,args,**kw)

def sample(data):
    def field(pattern):
        return int(re.search(pattern,data,re.M)[1])
    z = re.search(r'^ZRAM (\d+) (\d+) (\d+)',data,re.M)
    d = dict(pss_kib=sum(map(int,re.findall(r' Pss:\s+(\d+)',data))),
             swap_pss_kib=sum(map(int,re.findall(r'SwapPss:\s+(\d+)',data))),
             available_kib=field(r'^MemAvailable:\s+(\d+)'),peak=field('^CG_peak=(\\d+)'),
             current=field(r'^CG_current=(\d+)'),swap=field(r'^CG_swap.current=(\d+)'),
             high=field(r'^high (\d+)'),max=field(r'^max (\d+)'),stall_us=field(r'^full .*total=(\d+)'),
             zram_original=int(z[1]) if z else 0,zram_compressed=int(z[2]) if z else 0,zram_alloc=int(z[3]) if z else 0)
    require('7zFM.exe' in data and 'FEXServer' in data and d['pss_kib'] and field('^oom_kill (\\d+)')==0,'GUI health')
    d['accounted_kib']=d['pss_kib']+d['zram_alloc']//1024
    return d

def test(label):
    mode, trial=label.split('-')
    size=256
    require(mode=='recovery' and trial.isdigit(),'trial')
    meta=read(reports/f'single{size}.json')
    require(meta['sha256']=='f3eb3fda3622aab85ed41a23ad391f2fdc143f11fdb7e657c79227bbe1ee99e0' and meta['members']=={'single.bin':'f37aa1755df2d21d2d2653ea350b23054631f3dddd55534e19423aa39aef04d1'},'single member fixture')
    out=reports/'arm64'/label
    result=dict(mode=mode,label=label,inputs=inputs,version='1.3.16',index=sha(index),cms=sha(cms),
                original=meta['sha256'],members=len(meta['members']))
    def workflow(ui):
        g=ui.guest
        def run(cmd,timeout=120):
            g.offset=g.log.stat().st_size
            marker=f'F4_DONE_{time.monotonic_ns()}'
            g.send(f'(set -e; {cmd}); echo ZUNO_RC=$?; echo {marker}')
            data=g.wait(marker,timeout=timeout).decode(errors='replace').replace(chr(13),'')
            if 'ZUNO_RC=0' not in data: print(data[-650:],flush=True)
            require('ZUNO_RC=0' in data,cmd)
            return data
        result.update(qemu=ui.q.version,vcpus=len(ui.q.execute('query-cpus-fast')),
                      ram=ui.q.execute('query-memory-size-summary')['base-memory'])
        require(result['vcpus']==2 and result['ram']==2**30,'profile')
        run('mkdir -p /run/fex/{media,base,pack,root}; mount -t 9p -o ro,trans=virtio,version=9p2000.L zuno-updates /run/fex/media')
        mem='bash /run/fex/media/memory.sh '
        run('cd /run/fex; mkdir fix; mount -t tmpfs -o size=1M,nodev,nosuid tmpfs fix; install -D -m 0555 media/wineserver64 fix/usr/lib/wine/wineserver64')
        run('''cd /run/fex; sed 's|lowerdir=$PWD/pack|lowerdir=$PWD/fix:$PWD/pack|; s|lowerdir=/usr:|lowerdir=$PWD/fix/usr:/usr:|' media/service.sh >setup.sh; bash setup.sh setup cold; for f in root/usr/lib/wine/wineserver64 merged/lib/wine/wineserver64; do echo "2ba03e3f87e1e7e55094147fd784e4d99b13d84b0f090a8cc13880bb52190a0d  $f" | sha256sum -c; done''')
        begin=run(mem+'setup zstd')
        require(int(re.search(r'SwapTotal:\s+(\d+)',begin)[1])==524284,'ZRAM capacity')
        result['zram_mib']=512
        run("cd /sys/kernel/tracing; mountpoint -q . || mount -t tracefs tracefs .; echo 'sig == 9' > events/signal/signal_generate/filter; echo 1 > events/signal/signal_generate/enable")
        result['boot_id']=re.search(r'BOOT_ID=([a-f0-9-]+)',begin)[1]
        run("cd /proc/sys/vm; echo 4194304 >dirty_background_bytes; echo 12582912 >dirty_bytes; grep . dirty_background_bytes dirty_bytes")
        run('df -k /state; test "$(df -k --output=avail /state | tail -1)" -gt 1200000')
        run(f"cd /state/fex/prefix/drive_c/work; cp /run/fex/media/single{size}.zip mixed.zip; cp /run/fex/media/single{size}.sha256 members.sha256; chmod 644 mixed.zip members.sha256; echo '{meta['sha256']}  mixed.zip' | sha256sum -c -")
        run("""install -m 0444 /run/fex/media/{archive,extract,sink}.sh /run/fex/; sed -e 's/-p MemoryMax=768M/-p MemoryHigh=384M -p MemoryMax=768M/' -e 's|/bin/sh media/app.sh|/bin/bash /run/fex/archive.sh|' /run/fex/media/service.sh >/run/fex/large.sh""")
        c='/state/fex/prefix/drive_c'
        d='/run/fex/user'
        pre=run(f'cd /run/fex; bash media/reserve.sh consider; test ! -e reserve.active; touch auto; mkdir {c}/small; mount -t tmpfs -o size=32M,uid=992,gid=65534,mode=700,nodev,nosuid tmpfs {c}/small; df -B1 {c}/small')
        require('F3_RESERVE_DEFER' in pre,'idle reserve')
        def status():
            print(run('cd /run/fex/user; cat phases binaries || :; tail -n 12 *.log || :; tail -4 ../samples || :; journalctl -u zuno-fex-gui --no-pager -n 10; grep oom /proc/vmstat')[-1500:],flush=True)
        def phase(name):
            return run(f'cd {d}; for i in {{1..220}}; do if grep -q "^{name} " phases; then cat phases; exit 0; fi; if (( i % 20 == 0 )); then tail -2 phases; fi; grep -q "^ERROR " phases && break; systemctl is-active --quiet zuno-fex-gui || break; sleep .4; done; cat phases; exit 1',110)
        def screen(name,token):
            for i in range(8):
                time.sleep(1 if not i else 2)
                text=' '.join(ui.snap(name+str(i)).lower().split())
                if token in text:
                    result[name]=name+str(i)
                    return
            raise RuntimeError(name+' missing '+token+': '+text[:280])
        note='amber on cedar'
        digest=hashlib.sha256(note.encode()).hexdigest()
        def saved():
            run(f'cd {c}/work; for i in {{1..80}}; do test "$(cat four.txt)" != "{note}" || break; sleep .1; done; echo "{digest}  four.txt" |sha256sum -c; cat /proc/uptime')
        try:
            run('bash /run/fex/large.sh launch')
            phase('PE_AMD64')
            screen('archive','extract')
            run(f'touch {d}/edit')
            phase('EDIT')
            screen('editor','draft')
            result['before']=sample(run(mem+'sample'))
            run('cd /run/fex; bash media/stress.sh </dev/null >stress.log 2>&1 &')
            run('cd /run/fex; for i in {1..50}; do test ! -s samples || break; sleep .5; done; cat stress.log; test -s samples; cat held; head -1 samples; touch user/go')
            started=time.monotonic()
            chord(ui.q,'ctrl','a')
            ui.type_text(note)
            phase('START_out')
            chord(ui.q,'ctrl','s')
            saved()
            phase('DONE')
            screen('saved','amber')
            saved()
            result['note_sha256']=digest
            result['during']=sample(run(mem+'sample'))
            evidence=run(f'cd {d}; cat binaries hashes phases pre.log full.log out.log retry.log; cat /proc/swaps; tail -20 /sys/kernel/tracing/trace')
            (out/'archive-evidence.txt').write_text(evidence)
            for target in ['out','retry']:
                require(meta['members']['single.bin']+'  '+target+'/single.bin' in evidence,target)
            require(meta['sha256']+'  work/mixed.zip' in evidence,'input ZIP unchanged')
            time.sleep(max(0,63-(time.monotonic()-started)))
            stats=run('cd /run/fex; touch stop; for i in {1..80}; do test ! -e finished || break; sleep .5; done; test -e finished; cat samples; echo F4_READS=$(wc -l <reads); cat stress.log')
            (out/'pressure.txt').write_text(stats)
            require('F3_RESERVE_ON' in stats,'reserve')
            chord(ui.q,'alt','f4')
            phase('EDIT_CLOSED')
            screen('return','extract')
            run(f'touch {d}/reopen')
            phase('REOPEN')
            screen('reopened','amber')
            saved()
            chord(ui.q,'alt','f4')
            phase('EDIT_EXIT')
            screen('last','extract')
            chord(ui.q,'alt','f4')
            phases=phase('CLOSED')
            (out/'phases.txt').write_text(phases)
            run('for i in {1..50}; do systemctl is-active --quiet zuno-fex-gui || break; sleep .2; done; test "$(systemctl show zuno-fex-gui -p ActiveState --value)" = inactive')
        except Exception:
            status()
            raise
        release=run(f'cd /run/fex; umount {c}/small; cat /proc/swaps; bash media/reserve.sh release; cat /proc/swaps')
        require('F3_RESERVE_OFF' in release and re.search(r'SwapTotal:\s+524284 kB',release),'reserve release')
        end=run("""sync; for p in /proc/[0-9]*/status; do if grep -q '^Uid:[[:space:]]*992[[:space:]]' "$p" 2>/dev/null; then exit 1; fi; done; echo FEX_USER_IDLE; """+mem+'end')
        result['after_kib']=int(re.search(r'MemAvailable:\s+(\d+)',end)[1])
        require('vm_oom_kill=0' in end,'system OOM')
        ui.snap('desktop')
    print('Starting',label,flush=True)
    exercise=desktop['exercise']
    exercise.__globals__['Guest']=vm
    exercise('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk,reports),workflow=workflow,
             expected_version='1.3.16',expected_slot='B',memory_mib=1024,qa_serial_setup=pressure['restore_boot'],update_folder=kit)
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
