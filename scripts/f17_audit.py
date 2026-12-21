"""Compare saved data on immutable checkpoints, with read-only guest mounts."""
from f17_common import *
from f16_common import get
import io,zipfile,sqlite3
arch,kind,attempt=sys.argv[1:]
need(arch in ('amd64','arm64') and kind in ('zip','editor','android') and attempt.isdigit(),'arguments')
need(arch=='amd64' or kind=='android','ARM uses F16 data evidence')
logs,disks=hd/arch,bulk/arch
stages={'zip':['seed','verify','remove'],'editor':['editor','readback'],'android':['before','androidkeep']}[kind]
def point(stage):
    if stage=='before':
        src=read(next(logs.glob('androidkeep-*/result.json')))
        disk=Path(src['parent'])
        frozen(disk,src['digest'])
        return disk
    if stage=='readback':
        eligible=[]
        for item in logs.glob('readback-*/result.json'):
            job=hd/('serial-editor-'+item.parent.name+'.json')
            if job.exists() and read(job)['status']==0 and read(job)['overlaps']==0:
                eligible.append(item)
        item,=eligible
        d=disks/(item.parent.name+'.qcow2')
        frozen(d,read(item)['disk'])
        return d
    return get(disks,logs,stage)
points=list(map(point,stages))
rescue=package/'media'/arch/'managed-alpha-rescue.img'
need(sha(package/'release-index.json')==read(original_hd/'amd64/inputs.json')['index'],'index')
frozen(rescue,next(i['sha256'] for i in read(package/'release-index.json')['artifacts'] if i['path']==str(rescue.relative_to(package))))
out=logs/(kind+'-audit-'+attempt)
out.mkdir()
log=out/'rescue.log'
keys=read(scripts.parent/'config/c2-credentials.local.json')[arch]
def digest(data):return hashlib.sha256(data).hexdigest()
def inspect(tar,i):
    def data(item):
        f=tar.getmember(f'p{i}/'+item)
        need(f.isfile() and f.size < 8*1024*1024,'size')
        return tar.extractfile(f).read()
    if kind=='android':
        db=tmp/('db'+str(i))
        db.write_bytes(data('db'))
        if f'p{i}/wal' in tar.getnames():db.with_name(db.name+'-wal').write_bytes(data('wal'))
        dbcon=sqlite3.connect(db)
        try:
            need(dbcon.execute('pragma integrity_check').fetchone()==('ok',),'note integrity')
            note=read(next(logs.glob('androidkeep-*/result.json')))['source']['note']
            matches=[]
            for (table,) in dbcon.execute("select name from sqlite_master where type='table'"):
                for row in dbcon.execute('SELECT * FROM "'+table.replace('"','""')+'"'):
                    if note in row:matches.append((table,digest(repr(row).encode())))
            need(sorted(k for k,_ in matches)==['NoteContents','NoteMetadata'],'note content and metadata')
            return dict(note=note,record_sha256=dict(matches))
        finally:dbcon.close()
    z=data('maple.zip')
    with zipfile.ZipFile(io.BytesIO(z)) as f:
        need(f.namelist()==['welcome.txt'] and f.getinfo('welcome.txt').file_size==26,'member')
        member=f.read('welcome.txt')
        need(member==b'ZunoOS Windows workspace\r\n','original bytes')
    result=dict(archive=digest(z),member=digest(member))
    if kind=='editor':
        doc=data('note')
        need(doc in (b'copper river maple forest\r\n',b'copper river maple forest\n'),'editor content')
        result.update(note=digest(doc),length=len(doc))
    return result
with tempfile.TemporaryDirectory(dir=disks) as temp:
    tmp=Path(temp)
    export=tmp/'data.tar'
    with export.open('xb') as f:f.truncate(32<<20)
    dev=[]
    for i,p in enumerate(points):dev+=support['disk_args'](p,'qcow2',f'p{i}',True)
    dev+=support['disk_args'](export,'raw','export')
    vm=support['Guest'](arch,rescue,log,tmp,dev,readonly=True,prioritize_os_disk=True)
    def check(s):support['check'](vm,s,timeout=280)
    try:
        support['prompt'](vm)
        last='vd'+chr(98+len(points))
        check(f'mkdir /run/state /run/out; test "$(cat /sys/block/{last}/serial)" = export')
        for i,stage in enumerate(stages):
            block='vd'+chr(98+i)
            check(f'test "$(cat /sys/block/{block}/serial)" = p{i}; test "$(blockdev --getro /dev/{block})" = 1')
            vm.send(f'IFS= read -r key; printf %s "$key" | cryptsetup open --readonly --key-file - /dev/{block}6 point && echo OPENED; unset key')
            vm.send(keys['disk'])
            vm.wait('OPENED')
            cmd=f'mount -o ro,noload /dev/mapper/point /run/state; cd /run/state; d=/run/out/p{i}; mkdir "$d"; '
            exists='test ! -e' if stage in ('remove','androidkeep') else 'test -f'
            if kind=='android':
                cmd+=f'{exists} zuno-apk-registry/notepad; db=zuno-android/user/waydroid/data/data/com.farmerbb.notepad/databases/notepad.db; cp "$db" "$d/db"; if test -f "$db-wal"; then cp "$db-wal" "$d/wal"; fi; '
            else:
                cmd+=f'{exists} zuno-windows/.installed; {exists} zuno-windows/prefix/drive_c/7-Zip/7zFM.exe; cp zuno-windows/prefix/drive_c/work/maple.zip "$d/"; '
                if kind=='editor':
                    cmd+='test "$(cat zuno-notepad/prefix/.zuno-ready)" = "notepad++ 8.9.9.1"; sha256sum zuno-notepad/prefix/drive_c/notepad/notepad++.exe; cp zuno-notepad/work/saved-note.txt "$d/note"; '
            check(cmd+'cd /; umount /run/state; cryptsetup close point')
            print('Inspected',stage)
        check(f'cd /run/out; tar cf /dev/{last} p*; sync')
        vm.shutdown('poweroff -f')
    finally:
        vm.close()
        runpy.run_path(str(scripts/'fresh-apps-ui.py'))['host']['previous']['credentials_absent'](log,keys)
    with tarfile.open(export) as tf:
        results=[inspect(tf,i) for i in range(len(stages))]
    need(all(item==results[0] for item in results),'saved data changed')
    save(out/'verified.json',dict(disks=[str(p) for p in points],records=dict(zip(stages,results))))
    print('PASS',arch,kind,results[0])
