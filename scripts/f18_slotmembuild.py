"""Offline two-architecture compile for disposable A roots, never published."""
from core06_r2 import *
need(arch=='both','pair')
anchor=read(good('slotrbaccept','both')/'verified.json')
need(sha(r2/'release-index.json')==anchor['index'] and sha(other/'Rescue-1.3.19-R2/release-index.cms')==anchor['cms'],'anchor')
source=scripts.parent/'updates-c1-r1'
src=source/'src/main.rs'
text=src.read_text()
for t in ('MemoryHigh=32M','MemoryMax=64M','output.sync_data()','posix_fadvise','stage_bundle(&mut input','SYNC_INTERVAL: u64 = 2 * 1024 * 1024'):
    need(t in text,t)
compiler=runpy.run_path(str(scripts/'build-storage-profiles.py'))['build']
compiler.__globals__.update(bulk=scratch,reports=out)
compiler(task,modules=('updates-c1-r1',),recipe='compile-slotmem.sh')
staged=scratch/('build-'+task)
copies=['src/main.rs','Cargo.toml','Cargo.lock','.cargo/config.toml']
sources={f:sha(source/f) for f in copies}
need(all(sha(staged/'source/updates-c1-r1'/f)==h for f,h in sources.items()),'compiler inputs')
log=out/('build-'+task+'.log')
plain=re.sub(r'\x1b\[[0-9;]*m|\x0f','',log.read_text(errors='replace'))
counts=re.findall(r'test result: ok\. (\d+) passed; 0 failed',plain)
need(len(counts)==2 and min(map(int,counts))>=14,'updater regressions')
tools={}
for cpu,count in zip(('arm64','amd64'),counts):
    d=staged/'bin'/cpu
    p=d/'zuno-update'
    need((d/'SHA256SUMS').read_text().strip()==sha(p)+'  zuno-update','compiler checksum')
    b=p.read_bytes()
    need(b[:6]==b'\x7fELF\x02\x01' and int.from_bytes(b[18:20],'little')=={'amd64':62,'arm64':183}[cpu]
         and b'MemoryHigh=32M' in b and b'MemoryMax=64M' in b,'architecture and limits')
    p.chmod(0o500)
    tools[cpu]=dict(hash=sha(p),bytes=len(b),tests=int(count))
write(out/'verified.json',dict(arch=arch,index=anchor['index'],cms=anchor['cms'],tools=tools,
      installer=sha(scripts/'install-slot-updater.sh'),sources=sources,log=sha(log),physical_arm64='pending',release=False))
print('Built and tested',tools)
