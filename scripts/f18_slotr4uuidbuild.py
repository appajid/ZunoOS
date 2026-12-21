"""Compile the installer and the standalone exercise in the offline Debian VM."""
from core06_r4_index import *
need(arch=='both','build both')
sig,cpin=authenticate_r4()
basecase=good('slotr4uuidbase','amd64')
proof=read(basecase/'verified.json')
need(proof['cms']==cpin and proof['index']==ipin and proof['failures'] and proof['log']==sha(basecase/'probe.log'),'failure reproduced')
compiler=runpy.run_path(str(scripts/'build-storage-profiles.py'))['build']
compiler.__globals__.update(bulk=scratch,reports=out)
compiler(task,modules=('installer',),recipe='compile-slotuuid.sh')
staged=scratch/('build-'+task)
copies=['src/main.rs','src/boot_uuid.rs','src/desktop_storage.rs','Cargo.toml','Cargo.lock','.cargo/config.toml','examples/uuid-check.rs']
sources={f:sha(scripts.parent/'installer'/f) for f in copies}
need(all(sha(staged/'source/installer'/f)==h for f,h in sources.items()),'compiler inputs')
log=out/('build-'+task+'.log')
plain=re.sub(r'\x1b\[[0-9;]*m|\x0f','',log.read_text(errors='replace'))
counts=re.findall(r'test result: ok\. (\d+) passed; 0 failed',plain)
need(len(counts)==2 and min(map(int,counts))>=16,'installer regressions')
tools={}
for cpu,count in zip(('arm64','amd64'),counts):
    d=staged/'bin'/cpu
    p=d/'zuno-install'
    probe=d/'uuid-check'
    need((d/'SHA256SUMS').read_text()==''.join(sha(f)+'  '+f.name+'\n' for f in (p,probe)),'compiler checksum')
    for f in (p,probe):
        b=f.read_bytes()
        need(b[:6]==b'\x7fELF\x02\x01' and int.from_bytes(b[18:20],'little')=={'amd64':62,'arm64':183}[cpu]
             and b'M12_BOOT_UUID_VERIFIED' in b,'binary architecture and boot check')
        f.chmod(0o500)
    tools[cpu]=dict(hash=sha(p),bytes=p.stat().st_size,probe=sha(probe),tests=int(count))
write(out/'verified.json',dict(arch=arch,index=ipin,cms=cpin,candidate=cid,tools=tools,sources=sources,
      recipe=sha(scripts/'compile-slotuuid.sh'),log=sha(log),physical_arm64='pending',release=False))
print('Built and tested',tools)
