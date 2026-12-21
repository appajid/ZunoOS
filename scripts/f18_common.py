from pathlib import Path
import os, sys, json, subprocess, runpy, hashlib, tempfile, fcntl, re, shutil
os.umask(0o077)
scripts=Path(__file__).resolve().parent
sea=Path('/Volumes/Seagate')
base=Path('/Volumes/Macintosh HD2/ZunoOS/build')
evidence=base/'managed-alpha-1316-index-r2'
previous=sea/'ZunoOS-managed-alpha-1.3.16-qemu-r1'
package=sea/'ZunoOS-managed-alpha-1.3.16-qemu-r2'
scratch=sea/'ZunoOS-1316-r2-rescue-build'
oldkit=base/'managed-alpha-1316-index-r1/Offline-Signing'
trust=base.parent/'releases/A3.3-alpha-production-enrollment-r1/public-enrollment'
enrollment='189ee654bab36148aa6c57502290cc6ce54235b9250d795d1ad2dd3be06b76f5'
openssl='/opt/homebrew/opt/openssl@3/bin/openssl'
pin='fc3d1bce280036657f1ba85117dfbefb5cee741a9e9ff5ae07acf03654b88a98'
candidate='managed-alpha-1-3-16-qemu-r2'
arches=('amd64','arm64')
def need(v,s):
    if not v:raise ValueError(s)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,data):
    with p.open('x') as f:f.write(data if isinstance(data,str) else json.dumps(data,indent=2)+'\n')
def read(p):return json.loads(p.read_bytes())
task=sys.argv[1]
_,arch,idx=task.split('-')
out=evidence/task
if task.startswith('slot'):
    out=base/'slot-confirmation-1319-r1'/task
    scratch=sea/'ZunoOS-slot-confirmation-1319-r1'
need(sea.is_mount() and base.parents[1].is_mount() and out.is_dir() and
     all(p.resolve()==p for p in [scratch,package,previous,out,oldkit]),'storage')
with (sea/'ZunoOS-f17-isolated-r1/serial.lock').open() as f:
    try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:pass
    else:raise ValueError('use f18_queue')
need('f18_queue.py' in subprocess.check_output(['ps','-p',str(os.getppid()),'-o','command='],text=True),'queue')
tempfile.tempdir=str(sea)
def completed(stage,abi):
    ok=[]
    for p in evidence.glob(stage+'-'+abi+'-*/serial.json'):
        s=read(p)
        if s['status']==0 and not s['collisions'] and s['samples']>0:ok.append(p.parent)
    need(len(ok)==1,(stage,abi,ok))
    return ok[0]
verifier=oldkit/'verify-managed-alpha-release.py'
need(sha(verifier)=='e8a0d8dc225b0b17e059596aa6def73aa05f679b216301f3400d739f9d972351','verifier')
verify=runpy.run_path(str(verifier))
def digest(b):return hashlib.sha256(b).hexdigest()
def authenticated():
    index=(previous/'release-index.json').read_bytes()
    cms=(previous/'release-index.cms').read_bytes()
    need(digest(index)==pin and digest(cms)=='6737f2228a0372f0c320843fb67158868301dcb61907a504b6fc39325e948e3b','parent pins')
    verify['check_index_bytes'](openssl,index,cms,trust,enrollment)
    return json.loads(index,object_pairs_hook=verify['parse_object'])
def inventory():
    doc=authenticated()
    path=previous/'inventory/source-inventory.json'
    need(sha(path)==doc['source_inventory_sha256'],'source records')
    return read(path)
def media(a):return 'media/'+a+'/managed-alpha-rescue.img'
def update(a):return 'media/'+a+'/managed-alpha-update.raucb'
def stamp(p):
    s=p.stat()
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
# Compare both sides of C2ROOT separately from the full image digest.
def measure(p,copy=None):
    size=p.stat().st_size
    need(size==3584*1024**2 and not p.is_symlink(),'media size/path')
    before=stamp(p)
    h=hashlib.sha256()
    parts=[]
    with p.open('rb') as f:
        for end in [135168*512,790528*512,size]:
            part=hashlib.sha256()
            while f.tell()<end:
                b=f.read(min(2**20,end-f.tell()))
                need(b,'short input')
                part.update(b); h.update(b)
                if copy is not None:
                    if b.count(0)==len(b):copy.seek(len(b),1)
                    else:copy.write(b)
            parts.append(part.hexdigest())
    if copy is not None:
        copy.truncate(size); copy.flush(); os.fsync(copy.fileno())
    need(before==stamp(p),'concurrent modification')
    return dict(sha256=h.hexdigest(),bytes=size,before_root=parts[0],root=parts[1],after_root=parts[2])
