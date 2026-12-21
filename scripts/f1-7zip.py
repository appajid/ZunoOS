"""F1. Compare cold x64 Windows 7-Zip launches in isolated ARM64 QEMU children."""
import hashlib, json, os, re, runpy, subprocess, sys, tempfile, time
from pathlib import Path
from test_desktop import chord

os.umask(0o077)
scripts = Path(__file__).resolve().parent
src = Path('/Volumes/Seagate/ZunoOS-fex-wine-r1')
bulk = src.parent/'ZunoOS-f1-r1'
reports = Path('/Volumes/Macintosh HD2/ZunoOS/build/f1-r1')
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
    alg, high, trial = label.rsplit('-',2)
    require(alg in ('off','zstd','lzo-rle') and high in ('0','320','384','416','448','512') and trial.isdigit(),'profile')
    out=reports/'arm64'/label
    result=dict(label=label,algorithm=alg,high_mib=int(high),inputs=inputs,version='1.3.16',index=sha(index),cms=sha(cms),
                zip=prior['zip'],note=prior['note'])
    def workflow(ui):
        g=ui.guest
        def run(cmd,timeout=100):
            g.offset=g.log.stat().st_size
            marker=f'F1_DONE_{time.monotonic_ns()}'
            g.send(f'(set -e; {cmd}); echo ZUNO_RC=$?; echo {marker}')
            data=g.wait(marker,timeout=timeout).decode(errors='replace').replace(chr(13),'')
            if 'ZUNO_RC=0' not in data: print(data[-800:],flush=True)
            require('ZUNO_RC=0' in data,cmd)
            return data
        result.update(qemu=ui.q.version,vcpus=len(ui.q.execute('query-cpus-fast')),
                      ram=ui.q.execute('query-memory-size-summary')['base-memory'])
        require(result['vcpus']==2 and result['ram']==2**30,'profile')
        run('mkdir -p /run/fex/{media,base,pack,root}; mount -t 9p -o ro,trans=virtio,version=9p2000.L zuno-updates /run/fex/media')
        service='bash /run/fex/media/service.sh '
        mem='bash /run/fex/media/memory.sh '
        run(service+'setup cold')
        begin=run(mem+'setup '+alg)
        result['boot_id']=re.search(r'BOOT_ID=([a-f0-9-]+)',begin)[1]
        if high!='0':
            run(f"sed 's/-p MemoryMax=768M/-p MemoryHigh={high}M -p MemoryMax=768M/' /run/fex/media/service.sh > /run/fex/limited.sh")
            service='bash /run/fex/limited.sh '
        cursor=g.log.stat().st_size
        start=time.monotonic()
        run(service+'launch')
        while b'ZUNO_M8 FOCUS_LEAVE' not in g.log.read_bytes()[cursor:]:
            if time.monotonic()-start>45:
                run("systemctl show zuno-fex-gui -p ActiveState -p Result -p MemoryPeak; tail -20 /run/fex/user/gui.log; journalctl -u zuno-fex-gui -n 8 --no-pager; cat /proc/pressure/memory; grep MemAvailable /proc/meminfo")
                raise RuntimeError('No GUI focus within 45s')
            time.sleep(.05)
        focus=time.monotonic()
        result['focus_s']=round(focus-start,3)
        time.sleep(.9)
        screen=ui.snap('archive')
        require('Extract' in screen and 'Test' in screen and 'Packed' in screen, '7-Zip window')
        for key,delay in [('open',4),('settled',12)]:
            time.sleep(max(0,focus+delay-time.monotonic()))
            raw=run(mem+'sample')
            require('CG_max=805306368' in raw and 'CG_high='+('max' if high=='0' else str(int(high)*2**20)) in raw,'memory limits')
            result[key]=sample(raw)
            result[key]['sample_s']=round(time.monotonic()-focus,2)
            print(label,key,result['focus_s'],result[key],flush=True)
        chord(ui.q,'alt','f4')
        run('for n in {1..100}; do systemctl is-active --quiet zuno-fex-gui || break; sleep .3; done; test "$(systemctl show zuno-fex-gui -p ActiveState --value)" = inactive; tail -6 /run/fex/user/gui.log')
        data=run(service+'verify')
        require(data.count('Everything is Ok')>=2 and result['zip'] in data and result['note'] in data,'extraction or hashes')
        require('UNINSTALLED_DATA_RETAINED' in run(service+'uninstall'),'uninstall')
        end=run("""sync; for p in /proc/[0-9]*/status; do if grep -q '^Uid:[[:space:]]*992[[:space:]]' "$p" 2>/dev/null; then exit 1; fi; done; echo FEX_USER_IDLE; """+mem+'end')
        require('vm_oom_kill=0' in end,'system OOM')
        ui.snap('desktop')
    print('Starting',label,flush=True)
    exercise=desktop['exercise']
    exercise.__globals__['Guest']=vm
    exercise('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk,reports),workflow=workflow,
             expected_version='1.3.16',expected_slot='B',memory_mib=1024,qa_serial_setup=pressure['restore_boot'],update_folder=kit)
    trace=(out/'boot.log').read_text(errors='replace')
    require('reboot: Power down' in trace and trace.count('GRUB_SELECT slot=')==1 and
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
