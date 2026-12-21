"""Verify ordinary startup runs using signed rescue and the original frozen note."""
import os,sys,runpy
from pathlib import Path
s=runpy.run_path(str(Path(__file__).with_name('stability-1316.py')))
retry,check,read,write,sha,require,signed=(s[k] for k in ('retry','check','read','write','sha','require','signed'))

def audit(arch):
    folder,out=s['setup'](arch)
    rescue=signed['gate']['package']/'media'/arch/'managed-alpha-rescue.img'
    require(sha(rescue)==read(retry['recovery']/arch/'source.json')['rescue_sha256'],'Authenticated rescue')
    points={'seed':retry['disks']/arch/'cold.qcow2'}
    for label in ('cold1','cold2','cold3'):
        child=folder/(label+'.qcow2')
        retry['check_parent'](child,points['seed'])
        require(s['inspect'](arch,label)==read(out/label/'result.json'),'Boot result')
        points[label]=child
    records=retry['rollback']['audit']['inspect_checkpoints'](arch,'notepad',out,folder,points)
    original=read(retry['logs']/arch/'note-records.json')['cold']
    require(set(records)==set(points) and all(r==original for r in records.values()),'Saved records')
    write(out/'note-records.json',records)
    print(arch,'all four database snapshots matched',flush=True)
    expected=read(retry['logs']/arch/'roots.json')['B']
    size=signed['config'](s['work']/arch/'update-manifest.raucm').getint('image.rootfs','size')
    for label,child in list(points.items())[1:]:
        root=signed['hash_root'](child,folder,size,'B')
        require(root==expected,'Signed B readback '+label)
        write(out/label/'root.json',root)
        print(arch,label,'verified signed B',flush=True)

if __name__=='__main__':
    os.umask(0o077)
    audit(sys.argv[1])
