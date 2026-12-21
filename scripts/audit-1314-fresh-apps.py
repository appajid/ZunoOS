"""Inspect application data before and after the signed update, rollback and uninstall."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sqlite3
import tarfile
import tempfile
import zipfile

gate = runpy.run_path(str(Path(__file__).with_name('check-1314-fresh-apps.py')))
bulk, out, package, require = (gate[k] for k in ('bulk','out','package','require'))
vm = gate['retention']['support']
stages = ('seed','verify-B','verify-A','uninstall-B')


def inspect_checkpoints(arch, app, directory, scratch, checkpoints):
    records = read_checkpoints(arch, app, directory, scratch, checkpoints)
    require(all(item==records['seed'] for item in records.values()),'Persisted item changed')
    return records


def read_checkpoints(arch, app, directory, scratch, checkpoints):
    # Independent installs have different creation times. The caller must
    # compare records within each lineage after we check content and integrity.
    stages = tuple(checkpoints)
    require(len(stages)==4 and stages[0]=='seed','Require four checkpoints starting with seed')
    keys = json.loads((gate['scripts'].parent/'config/c2-credentials.local.json').read_bytes())[arch]
    devices = []
    for i, stage in enumerate(stages):
        disk = checkpoints[stage]
        require(not disk.stat().st_mode & 0o222, 'Closed checkpoint')
        devices += vm['disk_args'](disk,'qcow2',f'point{i}',True)
    records = {}
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        temp = Path(temp)
        archive=temp/'data.tar'
        with archive.open('xb') as handle:
            handle.truncate(32<<20)
        devices += vm['disk_args'](archive,'raw','export')
        log = directory/f'{app}-audit.log'
        g=vm['Guest'](arch,package/'media'/arch/'managed-alpha-rescue.img',log,temp,devices,readonly=True,prioritize_os_disk=True)
        try:
            vm['prompt'](g)
            vm['check'](g,'mkdir /run/point /run/exports; test "$(cat /sys/block/vdf/serial)" = export')
            for i,stage in enumerate(stages):
                block='vd'+chr(ord('b')+i)
                vm['check'](g,f'test "$(cat /sys/block/{block}/serial)" = point{i}; test "$(blockdev --getro /dev/{block})" = 1')
                g.send(f'IFS= read -r key; printf %s "$key" | cryptsetup open --readonly --key-file - /dev/{block}6 checkpoint && echo POINT_OPEN; unset key')
                g.send(keys['disk'])
                g.wait('POINT_OPEN')
                installed = stage != 'uninstall-B'
                marker={'mousepad':'zuno-native/mousepad.squashfs','notepad':'zuno-apk-registry/notepad','7zip':'zuno-windows/.installed'}[app]
                present = 'test -f' if installed else 'test ! -e'
                command = f'mount -o ro,noload /dev/mapper/checkpoint /run/point; cd /run/point; {present} {marker}; dest=/run/exports/point{i}; mkdir "$dest"; '
                if app=='mousepad':
                    command += f'cp zuno-user/mousepad-{arch}.txt "$dest/document"; '
                elif app=='7zip':
                    command += f'{present} zuno-windows/prefix/drive_c/7-Zip/7zFM.exe; cp zuno-windows/prefix/drive_c/work/maple.zip "$dest/archive.zip"; '
                else:
                    db='zuno-android/user/waydroid/data/data/com.farmerbb.notepad/databases/notepad.db'
                    command += f'cp {db} "$dest/notepad.db"; if test -f {db}-wal; then cp {db}-wal "$dest/notepad.db-wal"; fi; '
                vm['check'](g,command+'cd /; umount /run/point; cryptsetup close checkpoint')
            vm['check'](g,'cd /run/exports; tar cf /dev/vdf point0 point1 point2 point3; sync')
            g.shutdown('poweroff -f')
        finally:
            g.close()
            gate['qa']['desktop']['host']['previous']['credentials_absent'](log,keys)
        with tarfile.open(archive) as tar:
            for i,stage in enumerate(stages):
                name='point'+str(i)+'/'
                if app=='mousepad':
                    data=tar.extractfile(name+'document').read()
                    expected=f'ZunoOS native document {arch}'.encode()
                    require(data in (expected,expected+b'\n'),'Document differs')
                    record={'file_sha256':hashlib.sha256(data).hexdigest()}
                elif app=='7zip':
                    data=tar.extractfile(name+'archive.zip').read()
                    with zipfile.ZipFile(io.BytesIO(data)) as z:
                        require(z.namelist()==['welcome.txt'] and z.read('welcome.txt')==b'ZunoOS Windows workspace\r\n','Archive content')
                    record={'file_sha256':hashlib.sha256(data).hexdigest(),'member':'welcome.txt'}
                else:
                    folder=temp/f'point{i}'
                    folder.mkdir()
                    for part in ('notepad.db','notepad.db-wal'):
                        if name+part in tar.getnames():
                            (folder/part).write_bytes(tar.extractfile(name+part).read())
                    text='maple river '+('east' if arch=='arm64' else 'west')
                    matches=[]
                    with sqlite3.connect(folder/'notepad.db') as con:
                        require(con.execute('pragma integrity_check').fetchone()==('ok',),'Android database')
                        for (table,) in con.execute("select name from sqlite_master where type='table'"):
                            safe_table='"'+table.replace('"','""')+'"'
                            for row in con.execute('select * from '+safe_table):
                                if text in row:
                                    matches.append([table,list(row)])
                    require(matches,'Missing note in restored Android database')
                    record={'note':text,'records':matches}
                records[stage]=record
    return records


def inspect(arch, app):
    directory = out / arch
    checkpoints = {}
    for stage in stages:
        receipt = json.loads((directory/f'{app}-{stage}.json').read_bytes())
        checkpoints[stage] = bulk/arch/(receipt['label']+'.qcow2')
    records = inspect_checkpoints(arch,app,directory,bulk/arch,checkpoints)
    inventory=json.loads((package/'inventory/source-inventory.json').read_bytes())['architectures'][arch]
    current=json.loads((directory/f'{app}-verify-B.json').read_bytes())
    hasher=runpy.run_path(str(gate['scripts']/'audit-desktop-update-trial.py'))['hash_root']
    root=hasher(bulk/arch/(current['label']+'.qcow2'),bulk/arch,inventory['root_bytes'],'B')
    require(root['prefix_sha256']==inventory['root_sha256'],'Slot B differs from signed inventory')
    (directory/f'{app}-data.json').write_text(json.dumps(dict(checkpoints=records,slot_b=root),indent=2)+'\n')
    print(arch,app,'all four disk audits passed',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('app',choices=('7zip','notepad','mousepad'))
    args=parser.parse_args()
    inspect(args.arch,args.app)
