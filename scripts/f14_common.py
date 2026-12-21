from pathlib import Path
import json,subprocess,tempfile
import f13_common as f13
from f13_common import scripts,need,read,save,sha,frozen,ordered,disk_check,pin,fm,support,rescue,source,roots,baseline
bulk=f13.bulk.parent/'ZunoOS-f14-r1'
hd=f13.hd.parent/'f14-r1'
logs,disks=hd/'arm64',bulk/'arm64'
need(bulk.parent.is_mount() and hd.parents[2].is_mount() and not any(p.is_symlink() for p in (bulk,hd,logs,disks)),'mounts')
tempfile.tempdir=str(bulk)
start=f13.disks/'keep-cold-1.qcow2'
parent_sha='2c3eae7136a2f675e1f500f111f060798ccd295775ccebb8b08dad36a66a0782'
cache=scripts.parent/'cache/m11'
payload=cache/'notepad-amd64'
exe=payload/'notepad++.exe'
editor_sha='5518ad65f576b993c48da1878bda83a62f7a101d246aefab472379ca8800390c'
def last(label):
    record=read(logs/label/'result.json')
    path=disks/(label+'.qcow2')
    frozen(path,record['disk'])
    return path
def validate():
    need(sha(f13.hd/'SHA256SUMS')=='910e8278119f6e62182d218b23f3f5472119804bc7d956476e4d98b0517cf307','F13 evidence')
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=f13.hd,check=True)
    need(f13.inputs()==read(f13.logs/'source.json'),'F13 parent')
    prev=f13.start
    for s in f13.steps:
        disk=f13.last('keep',s)
        need(disk_check(disk,prev)==read(f13.logs/(disk.stem+'/result.json'))['disk'],'F13 lineage')
        prev=disk
    need(prev==start and sha(start)==parent_sha,'start')
    need(sha(cache/'npp.8.9.9.1.portable.minimalist.x64.7z')=='3a3afa949ff6a78dbcc3c52eeec71d97579a6ecc5876363ef5d8ef94a7f100e6','editor archive')
    need(sha(exe)==editor_sha and exe.stat().st_size==8594928,'editor identity')
    return dict(parent=str(start),disk=parent_sha,runtime=pin,editor=editor_sha,zip=baseline['zip'],roots=roots)
if __name__=='__main__':
    disks.mkdir(parents=True)
    logs.mkdir(parents=True)
    save(logs/'source.json',validate())
    print('F13 Keep Data lineage, signed base and editor verified')
