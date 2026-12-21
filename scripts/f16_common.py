"""F16 checks use only immutable inputs and disposable test disks."""
from pathlib import Path
import runpy,sys,time,tempfile,os,re,json,subprocess
import f15_common as prev
from f15_common import scripts,need,read,save,sha,frozen,ordered,disk_check,pin,fm,support,rescue,source,baseline,editor_sha,note
os.umask(0o077)
bulk=prev.bulk.parent/'ZunoOS-f16-r1'
hd=prev.hd.parent/'f16-r1'
need(bulk.parent.is_mount() and hd.parents[2].is_mount() and all(d.is_dir() and not d.is_symlink() for d in (bulk,hd)),'storage')
tempfile.tempdir=str(bulk)
first=prev.disks/'keep-cold-2.qcow2'
start_hash='7f42f7c09b757861512d93560aff2c1918882bd7ef263ff6afa988f57933a003'
build=hd/'build-1'
artifacts=read(build/'artifacts.json')
preview=bulk/'build-1/preview.qcow2'
need(artifacts['preview.squashfs']['sha256']=='c5cc17d454c784c6eb72e23eda2b1dd8cdcfb23feff894434f69b1fccb47128d','reviewed image')
need(sha(prev.hd/'SHA256SUMS')=='c3ce28f8e28d076a7e97d46eac8e97b75bf2dbd0d0cd0bb4004f70a3c70c4965','F15 inventory')
def paths(mode):
    need(mode in ('preview','signed'),'mode')
    disks,logs=bulk/mode/'arm64',hd/mode/'arm64'
    for d in (disks,logs):
        need(not d.parent.is_symlink() and not d.is_symlink(),'location')
        d.mkdir(exist_ok=True,parents=True)
    return disks,logs
def get(disks,logs,phase):
    item,=logs.glob(phase+'-*/result.json')
    disk=disks/(item.parent.name+'.qcow2')
    frozen(disk,read(item)['disk'])
    return disk
manifest='d1074abb337b82bde7a74fb4144ad6121ed6cc50d757a42b8decf7118d9089f3'
need(artifacts['update-manifest.raucm']['sha256']==manifest and artifacts['preview.qcow2']['sha256']=='534d3123abec9957e31590a1c9b8914e68bf96d5b2144b8245630163953bf276','inputs')
# Reuse the measured read-only rescue digest only within one test process.
# A changed file identity or modification time invalidates the run.
_rescue_stamp=None
def rescue_hash(path):
    global _rescue_stamp
    def stamp():
        st=path.stat()
        need(path==rescue and not path.is_symlink() and not st.st_mode&0o222,'read-only rescue')
        return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns
    now=stamp()
    if _rescue_stamp is None:
        frozen(path,source['rescue'])
        _rescue_stamp=now
    need(stamp()==_rescue_stamp,'rescue changed')
    return source['rescue']
