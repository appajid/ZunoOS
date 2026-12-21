"""Compare F16 normal and automatic rollback branches using read-only rescue."""
from pathlib import Path
import runpy,sys,tempfile,io,zipfile,hashlib,tarfile
from f16_common import *
from f12_common import exe_pin
vm=support
mode,num=sys.argv[1:]
disks,logs=paths(mode)
need(num.isdigit(),'attempt')
folder=logs/('audit-'+num)
folder.mkdir()
audit=read(build/'audit-1/verified.json')
need(audit['manifest']==manifest and audit['rescue']==source['rescue'],'verified inputs')
rescue_hash(rescue)
runtime='zuno-runtime/fex-wine.squashfs'
installer='zuno-user/7z2606-x64.exe'
drive='zuno-windows/prefix/drive_c'
app=drive+'/7-Zip/7zFM.exe'
work=drive+'/work'
archive_path=work+'/zuno.zip'
welcome=work+'/welcome.txt'
welcome_sha=hashlib.sha256(b'ZunoOS Windows workspace\r\n').hexdigest()
editor='zuno-windows/npp-prefix'
npp=editor+'/drive_c/editor/notepad++.exe'
doc=editor+'/drive_c/work/note.txt'
empty=hashlib.sha256(b'').hexdigest()
devices=[]
checks={}
points={phase:get(disks,logs,phase) for phase in ('stage','updated','rollback','fallback','cold')}
if mode=='signed':points['normal']=get(disks,logs,'normal')
export='vd'+chr(ord('b')+len(points))
for i,(label,disk) in enumerate(points.items()):
    devices+=vm['disk_args'](disk,'qcow2','point'+str(i),True)
    checks[label]={runtime:pin,installer:exe_pin,app:fm,welcome:welcome_sha,archive_path:baseline['zip'],'zuno-user/npp.exe':editor_sha}
    checks[label][npp]=editor_sha
    checks[label][doc]=note
print('Rescue and',len(points),'frozen snapshots checked')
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
        vm['check'](g,f'mkdir /run/point /run/exports; test "$(cat /sys/block/{export}/serial)" = export')
        for i,label in enumerate(points):
            block='vd'+chr(ord('b')+i)
            vm['check'](g,f'test "$(cat /sys/block/{block}/serial)" = point{i}; test "$(blockdev --getro /dev/{block})" = 1')
            g.send(f'IFS= read -r key; printf %s "$key" | cryptsetup open --readonly --key-file - /dev/{block}6 checkpoint && echo POINT_OPEN; unset key')
            g.send(keys['disk'])
            g.wait('POINT_OPEN')
            args=['mount -o ro,noload /dev/mapper/checkpoint /run/point','cd /run/point',f'echo F16_BEGIN_{label}',
                  f'test ! -e {drive}/journey.txt',f'test ! -e {drive}/install/7z2606-x64.exe']
            args+=['test -f zuno-windows/.installed','test -f '+drive+'/7-Zip/7z.exe',
                   f'test "$(stat -c %s {archive_path})" = 200',f'cp {archive_path} /run/exports/{label}.zip',
                   f'find {work} {drive}/7-Zip -type f -exec sha256sum {{}} + | LC_ALL=C sort > /run/exports/{label}.inventory']
            args+=[f'test "$(stat -c %s {doc})" = 19','echo ORIGINAL_NOTE']
            args+=['sha256sum '+' '.join(checks[label])+f' > /run/exports/{label}.sha',f'cat /run/exports/{label}.sha',
                   'cd /','umount /run/point','cryptsetup close checkpoint',f'echo F16_END_{label}']
            vm['check'](g,'; '.join(args),timeout=240)
            print(label,'read')
        vm['check'](g,f'cd /run/exports; tar cf /dev/{export} *.sha *.zip *.inventory; sync; sha256sum /dev/vdb4 /dev/vdb5 /dev/vdd4 /dev/vdd5 /dev/vdf4 /dev/vdf5',timeout=480)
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
            inventory=tar.extractfile(label+'.inventory').read()
            need(archive_path.encode() in inventory and b'7-Zip/7z.exe' in inventory and b'7-Zip/7zFM.exe' in inventory,'7-Zip inventory')
            if label=='stage':
                reference=(prev.logs/'audit-2/7zip-files.sha256').read_bytes()
                need(len(reference.splitlines())==109 and sha(prev.logs/'audit-2/7zip-files.sha256')==read(prev.logs/'audit-2/verified.json')['checkpoints']['keep-cold']['inventory'],'protected inputs')
                (folder/'7zip-files.sha256').write_bytes(reference)
            need(inventory==reference,'7-Zip files changed '+label)
            records[label]=dict(hashes=hashes,installed=npp in hashes,workspace='absent' if doc not in hashes else 'empty note' if hashes[doc]==empty else 'original note',protected_files=len(inventory.splitlines()),inventory=hashlib.sha256(inventory).hexdigest())
trace=log.read_text(errors='replace')
roots={k:audit[k] for k in 'AB'}
for device in ('vdb','vdd','vdf'):
    for slot,num in [('A',4),('B',5)]:
        need(roots[slot]['partition_sha256']+f'  /dev/{device}{num}' in trace,'system partition '+slot)
save(folder/'verified.json',dict(checkpoints=records,system=roots,disks={k:v.name for k,v in points.items()}))
print('Both slot hashes and all',len(points),'checkpoints passed')
