"""Compare five powered-off children read-only using the pinned rescue image."""
from pathlib import Path
import runpy,sys,tempfile,io,zipfile,hashlib,tarfile
from f11_common import (scripts,disks,logs,need,read,save,frozen,support as vm,rescue,
                        source,expected,roots,start,phases,inputs,hd)
need(sys.argv[1].isdigit(),'attempt')
need(inputs()==read(logs/'source.json'),'input inventory')
folder=logs/('audit-'+sys.argv[1])
folder.mkdir()
frozen(rescue,source['rescue'])
reference=read(hd.parent/'f10-r1/arm64/audit-2/verified.json')['checkpoints']['cold']
runtime='zuno-runtime/fex-wine.squashfs'
app='zuno-windows/prefix/drive_c/7-Zip/7zFM.exe'
archive_path='zuno-windows/prefix/drive_c/work/zuno.zip'
devices=[]
checks={}
parent=start
for i,label in enumerate(phases):
    record,=logs.glob(label+'-*/result.json')
    row=read(record)
    disk=disks/(record.parent.name+'.qcow2')
    need(row['parent']==parent.name and row['phase']==label,'ancestry')
    frozen(disk,row['disk'])
    devices+=vm['disk_args'](disk,'qcow2','point'+str(i),True)
    checks[label]={k:reference[k] for k in [app,archive_path]}
    if label in ('install','restored'):checks[label][runtime]=reference[runtime]
    parent=disk
print('Frozen checkpoints and rescue verified')
log=folder/'inspection.log'
keys=read(scripts.parent/'config/c2-credentials.local.json')['arm64']
records={}
with tempfile.TemporaryDirectory(dir=disks) as name:
    tmp=Path(name)
    archive=tmp/'checkpoints.tar'
    with archive.open('xb') as f:f.truncate(1<<20)
    devices+=vm['disk_args'](archive,'raw','export')
    g=vm['Guest']('arm64',rescue,log,tmp,devices,readonly=True,prioritize_os_disk=True)
    try:
        vm['prompt'](g)
        vm['check'](g,'mkdir /run/point /run/exports; test "$(cat /sys/block/vdg/serial)" = export')
        for i,label in enumerate(phases):
            block='vd'+chr(ord('b')+i)
            vm['check'](g,f'test "$(cat /sys/block/{block}/serial)" = point{i}; test "$(blockdev --getro /dev/{block})" = 1')
            g.send(f'IFS= read -r key; printf %s "$key" | cryptsetup open --readonly --key-file - /dev/{block}6 checkpoint && echo POINT_OPEN; unset key')
            g.send(keys['disk'])
            g.wait('POINT_OPEN')
            presence='test -f ' if runtime in checks[label] else 'test ! -e '
            vm['check'](g,'mount -o ro,noload /dev/mapper/checkpoint /run/point; cd /run/point; '
                'test -f zuno-windows/.installed; test ! -e zuno-windows/prefix/drive_c/journey.txt; '
                +presence+runtime+'; test -d zuno-runtime; test -z "$(find zuno-runtime -name \'.fex.*\' -print)"; '
                f'test "$(stat -c %s {archive_path})" = 200; '
                f'echo F11_BEGIN_{label}; sha256sum '+ ' '.join(checks[label])+f' > /run/exports/{label}.sha; cat /run/exports/{label}.sha; '
                f'cp {archive_path} /run/exports/{label}.zip; '
                f'cd /; umount /run/point; cryptsetup close checkpoint; echo F11_END_{label}',timeout=240)
            print(label,'read')
        vm['check'](g,'cd /run/exports; tar cf /dev/vdg *.sha *.zip; sync; sha256sum /dev/vdf4 /dev/vdf5',timeout=420)
        g.shutdown('poweroff -f')
    finally:
        g.close()
        runpy.run_path(str(scripts/'fresh-apps-ui.py'))['host']['previous']['credentials_absent'](log,keys)
    with tarfile.open(archive) as tar:
        for label in phases:
            hashes={k:v for v,k in (row.split() for row in tar.extractfile(label+'.sha').read().decode().splitlines())}
            need(hashes==checks[label],'runtime, application and ZIP hashes '+label)
            data=tar.extractfile(label+'.zip').read()
            need(hashlib.sha256(data).hexdigest()==expected['zip'],'exported ZIP')
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                need(z.namelist()==['journey.txt'] and z.testzip() is None,'archive integrity')
                member=z.read('journey.txt')
                need(member==b'F6 7-Zip on ARM64\r\nSaved across cold boots\r\n' and hashlib.sha256(member).hexdigest()==expected['member'],'saved content')
            records[label]=dict(hashes,member=expected['member'],zip_size=len(data),member_size=len(member))
trace=log.read_text(errors='replace')
for slot,num in [('A',4),('B',5)]:
    need(roots[slot]['partition_sha256']+f'  /dev/vdf{num}' in trace,'system partition '+slot)
save(folder/'verified.json',dict(checkpoints=records,system=roots))
print('Both full partitions and all five saved-data checks passed')
