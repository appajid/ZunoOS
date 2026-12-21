"""Compare encrypted data across recovered B, picker retry, first A boot and cold A boot."""
from pathlib import Path
import runpy,sys,tempfile,io,zipfile,hashlib,tarfile
from f10_common import (scripts,disks,logs,need,read,save,frozen,support as vm,rescue,
                        source,expected,roots,recovered)
pins={'zuno-runtime/fex-wine.squashfs':expected['pack'],'zuno-windows/prefix/drive_c/7-Zip/7zFM.exe':'a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931',
       'zuno-windows/prefix/drive_c/work/zuno.zip':expected['zip']}
need(sys.argv[1].isdigit(),'attempt')
folder=logs/('audit-'+sys.argv[1])
folder.mkdir()
frozen(rescue,source['rescue'])
checkpoints={'recovered':(recovered,read(logs/'source.json')['disk'])}
for phase in ('retry','updated','cold'):
    checkpoints[phase]=(disks/(phase+'.qcow2'),read(logs/phase/'result.json')['disk'])
devices=[]
for i,(label,(disk,pin)) in enumerate(checkpoints.items()):
    frozen(disk,pin)
    devices+=vm['disk_args'](disk,'qcow2','point'+str(i),True)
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
        vm['check'](g,'mkdir /run/point /run/exports; test "$(cat /sys/block/vdf/serial)" = export')
        for i,label in enumerate(checkpoints):
            block='vd'+chr(ord('b')+i)
            vm['check'](g,f'test "$(cat /sys/block/{block}/serial)" = point{i}; test "$(blockdev --getro /dev/{block})" = 1')
            vm['check'](g,f'test "$(blkid -s LABEL -o value /dev/{block}3)" = ZUNOBOOT; '
                        f'mount -o ro /dev/{block}3 /run/point; cd /run/point/grub; '
                        f'echo F10_BOOT_{label}; sha256sum grub.cfg; grub-editenv grubenv list; '
                        'cd /; umount /run/point; echo F10_BOOT_END')
            g.send(f'IFS= read -r key; printf %s "$key" | cryptsetup open --readonly --key-file - /dev/{block}6 checkpoint && echo POINT_OPEN; unset key')
            g.send(keys['disk'])
            g.wait('POINT_OPEN')
            vm['check'](g,'mount -o ro,noload /dev/mapper/checkpoint /run/point; cd /run/point; '
                'test -f zuno-windows/.installed; test ! -e zuno-windows/prefix/drive_c/journey.txt; '
                'test "$(stat -c %s zuno-windows/prefix/drive_c/work/zuno.zip)" = 200; '
                f'echo F10_BEGIN_{label}; sha256sum '+ ' '.join(pins)+f' > /run/exports/{label}.sha; cat /run/exports/{label}.sha; '
                f'cp zuno-windows/prefix/drive_c/work/zuno.zip /run/exports/{label}.zip; '
                f'cd /; umount /run/point; cryptsetup close checkpoint; echo F10_END_{label}',timeout=240)
            print(label,'read')
        vm['check'](g,'cd /run/exports; tar cf /dev/vdf *.sha *.zip; sync; sha256sum /dev/vde4 /dev/vde5',timeout=420)
        g.shutdown('poweroff -f')
    finally:
        g.close()
        runpy.run_path(str(scripts/'fresh-apps-ui.py'))['host']['previous']['credentials_absent'](log,keys)
    with tarfile.open(archive) as tar:
        for label in checkpoints:
            hashes={k:v for v,k in (row.split() for row in tar.extractfile(label+'.sha').read().decode().splitlines())}
            need(hashes==pins,'runtime, application and ZIP hashes '+label)
            data=tar.extractfile(label+'.zip').read()
            need(hashlib.sha256(data).hexdigest()==expected['zip'],'exported ZIP')
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                need(z.namelist()==['journey.txt'] and z.testzip() is None,'archive integrity')
                member=z.read('journey.txt')
                need(member==b'F6 7-Zip on ARM64\r\nSaved across cold boots\r\n' and hashlib.sha256(member).hexdigest()==expected['member'],'saved content')
            records[label]=dict(hashes,member=expected['member'],zip_size=len(data),member_size=len(member))
trace=log.read_text(errors='replace')
for slot,num in [('A',4),('B',5)]:
    need(roots[slot]['partition_sha256']+f'  /dev/vde{num}' in trace,'system partition '+slot)
boot={}
for label in checkpoints:
    section=trace.split('F10_BOOT_'+label+'\n',1)[1].split('F10_BOOT_END',1)[0]
    need('e4615688a3ebc508d0a1f4d2261d9e96665fd8cfc6da319aa54ccf2d4bcfa84d  grub.cfg' in section,'unmodified GRUB')
    boot[label]={k:v for k,v in (line.split('=',1) for line in section.splitlines() if '=' in line)}
    need(boot[label]['A_TRY']==('1' if label=='recovered' else '0') and boot[label]['A_OK']=='1','trial state '+label)
save(folder/'verified.json',dict(checkpoints=records,system=roots,boot=boot))
print('Both full partitions and all four saved-data checks passed')
