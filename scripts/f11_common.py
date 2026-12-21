"""Settings lifecycle on the ordinary signed ARM64 root from F10."""
import subprocess,tempfile
import f10_common as prev
from f10_common import scripts,need,ordered,read,save,sha,frozen,disk_check,roots,expected,source,rescue,support
hd=prev.hd.parent/'f11-r1'
bulk=prev.bulk.parent/'ZunoOS-f11-r1'
need(hd.parents[2].is_mount() and bulk.parent.is_mount() and not (hd.is_symlink() or bulk.is_symlink()),'volumes')
tempfile.tempdir=str(bulk)
logs,disks=hd/'arm64',bulk/'arm64'
start=prev.disks/'repeat.qcow2'
parent_sha=read(prev.logs/'repeat/result.json')['disk']
f6=bulk.parent/'ZunoOS-f6-r1'
pack=f6/'build-1/artifacts/zuno-fex-wine-1-arm64.squashfs'
damaged=f6/'qa-invalid-1.raw'
bad=read(hd.parent/'f6-r1/arm64/refuse-1/result.json')['damaged']
pin=expected['pack']
phases=('remove','missing','damaged','install','restored')
def inputs():
    need(sha(prev.hd/'SHA256SUMS')=='e98e62a5bf0d8cac56559564f8d10a7b66e267bc7d4153df52df2dfe536a491e','F10 inventory')
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=prev.hd,check=True)
    frozen(start,parent_sha)
    frozen(pack,pin)
    frozen(damaged,bad)
    need(bad!=pin and damaged.stat().st_size==pack.stat().st_size==244355072,'pack identity')
    return dict(parent=str(start),disk=parent_sha,pack=pin,damaged=bad,manifest=prev.proof['manifest_sha256'])
