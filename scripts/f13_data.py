"""Offline comparison of the F12 baseline and both F13 branches using read-only rescue."""
from pathlib import Path
import runpy,sys,tempfile,io,zipfile,hashlib,tarfile
from f13_common import (scripts,logs,need,read,save,frozen,support as vm,rescue,source,roots,
                        baseline,disks,last,pin,fm,exe_pin,steps,choices)
need(sys.argv[1].isdigit(),'attempt')
folder=logs/('audit-'+sys.argv[1])
folder.mkdir()
frozen(rescue,source['rescue'])
runtime='zuno-runtime/fex-wine.squashfs'
installer='zuno-user/7z2606-x64.exe'
drive='zuno-windows/prefix/drive_c'
app=drive+'/7-Zip/7zFM.exe'
work=drive+'/work'
archive_path=work+'/zuno.zip'
welcome=work+'/welcome.txt'
welcome_sha=hashlib.sha256(b'ZunoOS Windows workspace\r\n').hexdigest()
devices=[]
checks={}
points={'baseline':last('keep','start')}
for choice in choices:
    for step in steps:points[choice+'-'+step]=last(choice,step)
for i,(label,disk) in enumerate(points.items()):
    devices+=vm['disk_args'](disk,'qcow2','point'+str(i),True)
    checks[label]={runtime:pin,installer:exe_pin}
    if not label.endswith('-remove'):checks[label][app]=fm
    if label!='delete-remove':checks[label][welcome]=welcome_sha
    if not label.startswith('delete-'):checks[label][archive_path]=baseline['zip']
print('Rescue and seven frozen snapshots checked')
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
        vm['check'](g,'mkdir /run/point /run/exports; test "$(cat /sys/block/vdi/serial)" = export')
        for i,label in enumerate(points):
            block='vd'+chr(ord('b')+i)
            vm['check'](g,f'test "$(cat /sys/block/{block}/serial)" = point{i}; test "$(blockdev --getro /dev/{block})" = 1')
            g.send(f'IFS= read -r key; printf %s "$key" | cryptsetup open --readonly --key-file - /dev/{block}6 checkpoint && echo POINT_OPEN; unset key')
            g.send(keys['disk'])
            g.wait('POINT_OPEN')
            args=['mount -o ro,noload /dev/mapper/checkpoint /run/point','cd /run/point',f'echo F13_BEGIN_{label}',
                  f'test ! -e {drive}/journey.txt',f'test ! -e {drive}/install/7z2606-x64.exe']
            if app in checks[label]:
                args+=['test -f zuno-windows/.installed','echo REGISTERED']
            else:
                args+=['test ! -e zuno-windows/.installed',f'test ! -e {app}',f'test ! -e {drive}/7-Zip/7z.exe','echo APP_ABSENT']
            if archive_path in checks[label]:
                args+=[f'test "$(stat -c %s {archive_path})" = 200',f'cp {archive_path} /run/exports/{label}.zip','echo ZIP_PRESENT']
            elif label=='delete-remove':
                args+=[f'test ! -e {work}',f'test ! -L {work}','echo WORKSPACE_ABSENT']
            else:
                args+=[f'test ! -e {archive_path}',f'test "$(ls -A {work})" = welcome.txt','echo DEFAULT_ONLY']
            args+=['sha256sum '+' '.join(checks[label])+f' > /run/exports/{label}.sha',f'cat /run/exports/{label}.sha',
                   'cd /','umount /run/point','cryptsetup close checkpoint',f'echo F13_END_{label}']
            vm['check'](g,'; '.join(args),timeout=240)
            print(label,'read')
        vm['check'](g,'cd /run/exports; tar cf /dev/vdi *.sha *.zip; sync; sha256sum /dev/vde4 /dev/vde5 /dev/vdh4 /dev/vdh5',timeout=480)
        g.shutdown('poweroff -f')
    finally:
        g.close()
        runpy.run_path(str(scripts/'fresh-apps-ui.py'))['host']['previous']['credentials_absent'](log,keys)
    with tarfile.open(archive) as tar:
        for label in points:
            hashes={k:v for v,k in (row.split() for row in tar.extractfile(label+'.sha').read().decode().splitlines())}
            need(hashes==checks[label],'persisted hashes '+label)
            if archive_path in hashes:
                data=tar.extractfile(label+'.zip').read()
                need(hashlib.sha256(data).hexdigest()==baseline['zip'],'ZIP hash')
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    need(z.namelist()==['journey.txt'] and z.testzip() is None,'CRC')
                    member=z.read('journey.txt')
                    need(member==b'F6 7-Zip on ARM64\r\nSaved across cold boots\r\n' and hashlib.sha256(member).hexdigest()==baseline['member'],'saved content')
                hashes['member']=baseline['member']
            records[label]=dict(hashes=hashes,registered=app in hashes,workspace='original' if archive_path in hashes else 'absent' if label=='delete-remove' else 'welcome only')
trace=log.read_text(errors='replace')
for device in ('vde','vdh'):
    for slot,num in [('A',4),('B',5)]:
        need(roots[slot]['partition_sha256']+f'  /dev/{device}{num}' in trace,'system partition '+slot)
save(folder/'verified.json',dict(checkpoints=records,system=roots,disks={k:v.name for k,v in points.items()}))
print('Both cold systems and all seven data checkpoints passed')
