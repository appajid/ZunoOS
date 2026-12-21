"""QA only. FEX/Wine x64 7-Zip on signed ZunoOS ARM64 1.3.16, private QEMU overlays."""
from pathlib import Path
import os, sys, time, runpy, subprocess, json, hashlib, re
from test_desktop import chord

os.umask(0o077)
bulk = Path('/Volumes/Seagate/ZunoOS-fex-wine-r1')
reports = Path('/Volumes/Macintosh HD2/ZunoOS/build/fex-wine-r1')
scripts = Path(__file__).resolve().parent
label, phase = sys.argv[1:3]
if not re.fullmatch(r'[a-z0-9-]+', label) or phase not in ('install','cold'):
    raise ValueError('Choose a new run label and install or cold')
mib = 1024
p = runpy.run_path(str(scripts/'check-1313-pressure.py'))
pressure = p['pressure']
desktop = pressure['session']['desktop']
pins, rel, package, _, _ = p['prior']['retry']['rollback']['clean_1316_paths']()
sha, read, require = p['sha'], p['read'], p['require']
index, cms = package/'release-index.json', package/'release-index.cms'
require(sha(index)==pins['index_pin'] and sha(cms)==pins['cms_pin'], 'release pins')
import tempfile
tempfile.tempdir = str(bulk)
r = rel['r']
r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(), rel['trust'], rel['enrollment'])
inventory = package/'inventory/source-inventory.json'
require(sha(inventory)==read(index)['source_inventory_sha256'], 'inventory')
spec = read(inventory)['architectures']['arm64']
ref = read(rel['evidence']/'usb-input-hotplug/arm64/result.json')['root_readback']
require(ref['prefix_sha256']==spec['root_sha256'], 'target root')
kit = bulk/'payload'
inputs = {'windows.squashfs':'6faf9c22b8645231f389c0c7b919b9a4184cc155cd23d155f5aa02b4642d4e96',
          'payload/7z2606-x64.exe':'9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec',
          'payload/FEX':'805a2385fd7ef87935599a0266ddaacb2cbf183155a85423deaecea0f0076a6f',
          'payload/FEXServer':'fe3d6f9713ff72f0920e16b9d112139287cf77c63dee77bda60526afe2676915'}
if phase=='install':
    inputs['root.squashfs']='c47e2aef841f7ff4ca6aed10e41e6deb976a176739b598315c27ddf99c199317'
for name in ('app','libs','compact','service'):
    inputs['payload/'+name+'.sh'] = sha(scripts/'fex-7zip'/(name+'.sh'))
for file, digest in inputs.items():
    require(sha(bulk/file)==digest and not (bulk/file).is_symlink(), file)
require(set(kit.iterdir())=={bulk/k for k in inputs if k.startswith('payload/')}, 'Unexpected payload')
require(os.path.ismount('/Volumes/Seagate') and os.path.ismount('/Volumes/Macintosh HD2'), 'external disks')
directory = bulk/'arm64'
out = reports/'arm64'/label
result = dict(phase=phase,inputs=inputs,version='1.3.16',index=sha(index),cms=sha(cms))
if phase=='install':
    parent = '/Volumes/Seagate/ZunoOS-1316-r1-pressure/arm64/fixture-1'
else:
    original = sys.argv[3]
    require(re.fullmatch(r'[a-z0-9-]+', original) is not None, 'label')
    previous = read(out.parent/original/'result.json')
    require(previous['phase']=='install' and previous['readback']==ref, 'prior install')
    require(all(previous['inputs'][k]==v for k,v in inputs.items()), 'same prototype')
    parent = label+'-fixture'
    pressure['prepare']('arm64',directory,out.parent/parent,directory/(original+'.qcow2'),rel)

def vm(arch,disk,log,tmp,args,**kw):
    for media in (['windows','root'] if phase=='install' else ['windows']):
        args.extend(['-drive',f'file={bulk}/{media}.squashfs,format=raw,if=none,id={media},readonly=on',
                     '-device',f'virtio-blk-pci,drive={media},serial=fex-{media}'])
    return desktop['Guest'](arch,disk,log,tmp,args,**kw)

def workflow(ui):
    g = ui.guest
    def run(cmd, timeout=120):
        g.offset=g.log.stat().st_size
        marker=f'FEX_DONE_{time.monotonic_ns()}'
        g.send(f'(set -e; {cmd}); echo ZUNO_RC=$?; echo {marker}')
        data=g.wait(marker,timeout=timeout).decode(errors='replace').replace(chr(13),'')
        print(data[-550:],flush=True)
        require('ZUNO_RC=0' in data, cmd)
        return data
    result.update(qemu=ui.q.version,vcpus=len(ui.q.execute('query-cpus-fast')),
                  ram=ui.q.execute('query-memory-size-summary')['base-memory'])
    require(result['vcpus']==2 and result['ram']==mib*2**20, 'QEMU profile')
    run('mkdir -p /run/fex/{media,base,pack,root}; mount -t 9p -o ro,trans=virtio,version=9p2000.L zuno-updates /run/fex/media')
    service='bash /run/fex/media/service.sh '
    run(service+'setup '+phase)
    note=hashlib.sha256(b'ZunoOS ARM64 FEX Wine 7-Zip 26.06\r\n').hexdigest()
    if phase=='install':
        text=run(service+'install',190)
        require('7-Zip 26.06 (x64)' in text and 'Everything is Ok' in text and text.count('PE_AMD64')==2,'Windows arch')
        result['zip']=re.search(r'([a-f0-9]{64})  work/zuno.zip',text)[1]
        require(note+'  work/zuno.txt' in text, 'note')
    else:
        result['zip']=previous['zip']
    result['note']=note
    start=time.monotonic()
    run(service+'launch')
    deadline=start+35
    while 'FOCUS_LEAVE' not in g.log.read_text(errors='replace').split('ZUNO_M8 LOGIN_ACTIVE')[-1].split('ZUNO_M8 FOCUS_ENTER')[-1]:
        require(time.monotonic()<deadline,'No window')
        time.sleep(.1)
    result['focus_s']=round(time.monotonic()-start,3)
    time.sleep(.9)
    screen=ui.snap('archive')
    require('Extract' in screen and 'Test' in screen and 'Packed' in screen,'Expected 7-Zip file manager')
    time.sleep(2)
    stats=run("""d=/sys/fs/cgroup/system.slice/zuno-fex-gui.service; systemctl is-active zuno-fex-gui; cat "$d/memory.events"; echo PEAK=$(cat "$d/memory.peak"); grep MemAvailable /proc/meminfo; for pid in $(cat "$d/cgroup.procs"); do echo PID=$pid $(cat /proc/$pid/comm) $(grep '^Pss:' /proc/$pid/smaps_rollup); done; du -sk /state/fex /state/fex-libs""")
    result['pss_kib']=sum(map(int,re.findall(r'Pss:\s+(\d+)',stats)))
    require('7zFM.exe' in stats and result['pss_kib']>0 and 'oom_kill 0' in stats,'GUI process')
    chord(ui.q,'alt','f4')
    run('for n in {1..50}; do systemctl is-active --quiet zuno-fex-gui || break; sleep .3; done; test "$(systemctl show zuno-fex-gui -p ActiveState --value)" = inactive; cat /run/fex/user/gui.log | tail -6')
    if phase=='cold':
        text=run(service+'verify')
        require(text.count('Everything is Ok')>=2 and result['zip'] in text and note in text, 'extract and test')
        require('UNINSTALLED_DATA_RETAINED' in run(service+'uninstall'),'uninstall')
    run("""sync; for p in /proc/[0-9]*/status; do if grep -q '^Uid:[[:space:]]*992[[:space:]]' "$p" 2>/dev/null; then echo "Running $p"; exit 1; fi; done; echo FEX_USER_IDLE; grep MemAvailable /proc/meminfo""")
    ui.snap('desktop')

exercise=desktop['exercise']
exercise.__globals__['Guest']=vm
exercise('arm64','desktop',label,parent,'reboot',location=(bulk,reports),workflow=workflow,
         expected_version='1.3.16',expected_slot='B',memory_mib=mib,
         qa_serial_setup=pressure['restore_boot'],update_folder=kit)
trace=(out/'boot.log').read_text(errors='replace')
require('reboot: Power down' in trace and trace.count('GRUB_SELECT slot=')==1 and
        not any(err in trace for err in ('Kernel panic','Oops:','oom-kill:', 'HEALTH_FAILED', 'SQUASHFS error','EXT4-fs error')), 'guest health')
disk=directory/(label+'.qcow2')
subprocess.run(['qemu-img','check','-q',disk],check=True)
result['readback']=pressure['session']['retry']['rollback']['trial']['hash_root'](disk,directory,spec['root_bytes'],'B')
require(result['readback']==ref, 'signed root readback')
(out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
print(label,'passed',flush=True)
