"""Audit the powered-off application's encrypted data with the test disk attached read-only."""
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

scripts=Path(__file__).resolve().parent
lab=runpy.run_path(str(scripts/'provision-fresh-uninstall.py'))
support=lab['support']


def audit(arch, label, *, location=None):
    os.umask(0o077)
    disks, reports = location or (lab['disks'],lab['reports'])
    out=reports/arch/label
    result=json.loads((out/'verified.json').read_bytes())
    source=Path(result['disk'])
    if source.stat().st_mode & 0o222 or source != disks/arch/(label+'.qcow2'):
        raise ValueError('Expected a finalized test disk')
    baseline=json.loads((lab['reports']/arch/'provision/verified.json').read_bytes())
    android=result['app']=='notepad'
    keep=result['phase']!='delete'
    keys=json.loads((scripts.parent/'config/c2-credentials.local.json').read_bytes())[arch]
    proof=json.loads((support['reports']/'arm64-stage-r2/receipt.json').read_bytes())
    rescue=Path(proof['media'])
    if support['sha'](rescue)!=proof['media_sha256']:
        raise ValueError('Observer image changed')
    with tempfile.TemporaryDirectory(dir=disks/arch) as d:
        tmp=Path(d)
        export=tmp/'files.tar'
        with export.open('xb') as fd:
            fd.truncate(4<<20)
        dev=support['disk_args'](source,'qcow2','audit-data',True)+support['disk_args'](export,'raw','audit-export')
        log=out/'data-audit.log'
        if log.exists():
            log = out / 'data-audit-recheck.log'
        g=support['Guest']('arm64',rescue,log,tmp,dev,readonly=True,image_format='qcow2',prioritize_os_disk=True)
        try:
            support['prompt'](g)
            support['check'](g,'test "$(cat /sys/block/vdb/serial)" = audit-data; test "$(blockdev --getro /dev/vdb)" = 1; '
                             'test "$(blockdev --getsize64 /dev/vdb6)" = 6979321856; test "$(cat /sys/block/vdc/serial)" = audit-export')
            g.send("IFS= read -r key; printf %s \"$key\" | cryptsetup open --readonly --key-file - /dev/vdb6 auditstate && echo AUDIT_STATE_OPEN; unset key")
            g.send(keys['disk'])
            g.wait('AUDIT_STATE_OPEN')
            archive='zuno-windows/prefix/drive_c/work/maple.zip'
            db='zuno-android/user/waydroid/data/data/com.farmerbb.notepad/databases/notepad.db'
            check=('test -f zuno-apk-registry/notepad; '
                   f'for f in {db} {db}-wal; do if test -f "$f"; then set -- "$@" "$f"; fi; done'
                   if android else
                   f'test -f zuno-windows/.installed; test -f zuno-windows/prefix/drive_c/7-Zip/7zFM.exe; '
                   + (f'test -f {archive}; set -- "$@" {archive}' if keep else f'test ! -e {archive}'))
            support['check'](g,'mkdir /run/userdata; mount -o ro,noload /dev/mapper/auditstate /run/userdata; cd /run/userdata; '
                              'set -- zuno-user/personal.txt; '+check+'; tar cf /dev/vdc "$@"; sync; cd /; umount /run/userdata; cryptsetup close auditstate')
            g.shutdown('poweroff -f')
        finally:
            g.close()
            runpy.run_path(str(scripts/'run-rc2-signed.py'))['credentials_absent'](log,keys)
        with tarfile.open(export) as tar:
            personal=hashlib.sha256(tar.extractfile('zuno-user/personal.txt').read()).hexdigest()
            if personal!=baseline['fixtures']['personal.txt']:
                raise ValueError('Personal file mismatch')
            evidence=dict(personal_sha256=personal, data_retained=keep)
            if android:
                matches={}
                if db in tar.getnames():
                    for name in [db,db+'-wal']:
                        if name in tar.getnames():
                            (tmp/Path(name).name).write_bytes(tar.extractfile(name).read())
                    with sqlite3.connect(tmp/'notepad.db') as con:
                        if con.execute('pragma integrity_check').fetchone() != ('ok',):
                            raise ValueError('Notepad database integrity check failed')
                        for (name,) in con.execute("select name from sqlite_master where type='table'"):
                            table='"'+name.replace('"','""')+'"'
                            count=sum(result['note'] in row for row in con.execute('select * from '+table))
                            if count:
                                matches[name]=count
                if bool(matches)!=keep:
                    raise ValueError(f'Unexpected note content in app tables: {matches}')
                evidence.update(note=result['note'],matching_tables=matches,database_present=db in tar.getnames())
            elif keep:
                data=tar.extractfile(archive).read()
                digest=hashlib.sha256(data).hexdigest()
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    if digest!=baseline['fixtures']['maple.zip'] or z.read('maple.txt')!=b'ZunoOS desktop profile archive retention\n':
                        raise ValueError('ZIP mismatch')
                evidence.update(zip_sha256=digest,member='maple.txt')
            else:
                evidence['zip_absent']=True
    evidence.update(observer='arm64 read-only post-shutdown inspection',log_file=log.name,log_sha256=support['sha'](log))
    (out/'data-audit.json').write_text(json.dumps(evidence,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('label')
    audit(**vars(p.parse_args()))
