"""Read the guest GPT and hash the inactive slot independently after each GUI request."""
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import runpy
import struct
import subprocess
import tempfile
import zlib

cfg=runpy.run_path(str(Path(__file__).with_name('build-desktop-update-trial.py')))


def hash_root(disk, directory, digest_bytes, slot="B"):
    if slot not in ("A", "B"):
        raise ValueError("Unknown root slot")
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        gpt=Path(tmp)/'gpt'
        subprocess.run(['qemu-img','dd','-f','qcow2','-O','raw','bs=512','count=34',
                        'if='+str(disk),'of='+str(gpt)],check=True,capture_output=True)
        data=gpt.read_bytes()
        header=data[512:1024]
        if header[:8] != b'EFI PART': raise ValueError('GPT required')
        start,count,entry_size,crc=struct.unpack_from('<QIII',header,72)
        table=data[start*512:start*512+count*entry_size]
        if len(table)!=count*entry_size or zlib.crc32(table)!=crc: raise ValueError('Bad partition table')
        match=[]
        for off in range(0,len(table),entry_size):
            name=table[off+56:off+128].decode('utf-16le').rstrip('\0')
            if name=='ZUNO_ROOT_'+slot:
                first,last=struct.unpack_from('<QQ',table,off+32)
                match.append((first*512,(last-first+1)*512))
        (offset,size),=match
        if digest_bytes>size: raise ValueError('Signed payload exceeds slot')
        dst=Path(tmp)/'partition.raw'
        opts=f'driver=raw,offset={offset},size={size},file.driver=qcow2,file.file.driver=file,file.file.filename={disk}'
        subprocess.run(['qemu-img','convert','--image-opts','-O','raw',opts,dst],check=True)
        full,root=hashlib.sha256(),hashlib.sha256()
        with dst.open('rb') as f:
            remaining=digest_bytes
            while block:=f.read(1024*1024):
                full.update(block)
                if remaining:
                    used=min(remaining,len(block));root.update(block[:used]);remaining-=used
        return dict(offset=offset,bytes=size,partition_sha256=full.hexdigest(),prefix_sha256=root.hexdigest())


def audit(arch, attempt, test_id):
    disk_base=cfg['bulk']/arch/attempt
    disks=disk_base/test_id/arch
    out=cfg['report']/arch/attempt/test_id/arch
    ini=configparser.ConfigParser()
    manifest=cfg['report'].parent/'fresh-retention-ab-r1'/arch/'update-manifest.raucm'
    expected=json.loads((cfg['report'].parent/'fresh-recovery-1311-r1/Verified-inputs.json').read_bytes())['architectures'][arch]
    if hashlib.sha256(manifest.read_bytes()).hexdigest()!=expected['manifest_sha256']: raise ValueError('Manifest hash')
    ini.read(manifest)
    size=ini.getint('image.rootfs','size')
    data={}
    for label in ('initial','refuse','accept'):
        src=(disks/(label+'.qcow2')).resolve()
        if src.stat().st_mode & 0o222: raise ValueError('Disk not frozen')
        data[label]=hash_root(src,disk_base,size)
    if data['initial']!=data['refuse']: raise ValueError('Refused request changed the inactive slot')
    if data['accept']['prefix_sha256']!=ini['image.rootfs']['sha256']: raise ValueError('Installed payload digest mismatch')
    if data['initial']['prefix_sha256']==data['accept']['prefix_sha256']: raise ValueError('No distinguishable update')
    (out/'slot-readback.json').write_text(json.dumps(data,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for arg in ('arch','attempt','test_id'): p.add_argument(arg)
    audit(**vars(p.parse_args()))
