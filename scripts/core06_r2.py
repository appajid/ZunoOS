"""Recovery-binding rebuild of the 1.3.19 R1 media. No key mounts or network."""
from core06 import *
from f18_vm import assemble,strict_fsck
r2=sea/'ZunoOS-managed-alpha-1.3.19-qemu-r2'
rid='managed-alpha-1-3-19-qemu-r2'
r1index='23570fd9ad38a91c268cd8554a977348b1bca5e321f1cb8bb35cbe2413fadb24'
r1cms='e6847960c4c458ff064384d8818f92f0283a3b8c4eb10d78f49eac952f443e3b'
def parent_info():
    p,inv,checks=frozen()
    cms=other/'release-index.cms'
    need(p['index']==r1index and sha(cms)==r1cms and cms.resolve()==cms,'parent pins')
    verify['check_index_bytes'](openssl,(release/'release-index.json').read_bytes(),cms.read_bytes(),trust,enrollment)
    return inv,checks
def tool(cpu):
    job=good('slottool','both')
    record=read(job/'verified.json')
    comp=read(good('slotprobe',cpu)/'verified.json')
    src=scripts.parent/'rescue/src/main.rs'
    binary=scratch/('build-'+job.name)/'bin'/cpu/'zuno-rescue'
    need(binary.resolve()==binary and sha(binary)==record['tools'][cpu]==comp['tool'] and comp['comparison_passes']==30
         and sha(src)==record['source']=='1cef930f602371c8d3b10d3fb29f2fd78fd0069c110d62420ae05622efb08144','tested binder')
    return binary,comp['tool']
def result(step,cpu=arch):
    return read(good('slotrb'+step,cpu)/'verified.json')
def built(cpu=arch):
    b=result('make',cpu)
    disk=Path(b['file'])
    need(disk.resolve()==disk and stamp(disk)==b['stamp'] and not disk.stat().st_mode&0o222,'immutable build')
    return b,disk
