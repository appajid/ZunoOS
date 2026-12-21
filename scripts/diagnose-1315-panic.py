"""Resolve the single 1.3.15 pre-signing panic against the local M12 build.

Read only the saved trace and pinned x86-64 kernel. The internal jump-label
layout is specific to this exact build. No running guest memory is read.
"""
from compression import zstd
import hashlib
import json
from pathlib import Path
import re
import struct

build = Path(__file__).resolve().parents[1]/'build'


def diagnose():
    log = (build/'android-registration-1315-r1/amd64/fresh-1/boot.log').read_bytes()
    blob = (build/'kernel-7.3.4-amd64/vmlinuz').read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    if digest!='8b76734eeb3821a6153268bf89b91722caad3ea8af5c338dba22fbf3097fc3d2' or \
       blob!=(build/'m12-k734r2-stage-amd64/vmlinuz').read_bytes():
        raise ValueError('Kernel identity changed')
    if hashlib.sha256(log).hexdigest()!='cee4c047e6d5a658e6125df3f13fd1968f0febb4b2d3cc1df9bf7ede30d29966':
        raise ValueError('Original trace identity changed')
    trace=log.decode(errors='replace')
    crash=trace[trace.index('ZUNO_APK_START task=install'):trace.index('Kernel panic - not syncing: Fatal exception in interrupt')]
    if 'ZUNO_APK_RUNTIME_READY' in crash or 'Oops: int3:' not in crash or 'ttwu_do_activate+0x112/0x1d0' not in crash:
        raise ValueError('Unexpected failure phase')
    before,after=re.search(r'Code: ([0-9a-f ]+) eb <50> ([0-9a-f ]+)',crash).groups()
    left,right=bytes.fromhex(before),bytes.fromhex(after)
    elf=zstd.ZstdDecompressor().decompress(blob[blob.index(bytes.fromhex('28b52ffd')):])
    table,=struct.unpack_from('<Q',elf,40)
    size,count,strings=struct.unpack_from('<HHH',elf,58)
    sections=[struct.unpack_from('<IIQQQQIIQQ',elf,table+n*size) for n in range(count)]
    names=elf[sections[strings][4]:sections[strings][4]+sections[strings][5]]
    def section(label):
        s,=[s for s in sections if names[s[0]:].split(b'\0',1)[0]==label]
        return s
    def offset(addr):
        s,=[s for s in sections if s[1]==1 and s[3]<=addr<s[3]+s[5]]
        return s[4]+addr-s[3]
    context=left+bytes.fromhex('6690')+right
    if elf.count(context)!=1:
        raise ValueError('Ambiguous instruction context')
    text=section(b'.text')
    site=text[3]+elf.index(context)+len(left)-text[4]
    ro=section(b'.rodata')
    matches=[]
    for pos in range(0,ro[5]-15,4):
        base=ro[3]+pos
        delta,=struct.unpack_from('<i',elf,ro[4]+pos)
        if base+delta!=site:
            continue
        target,key=struct.unpack_from('<iq',elf,ro[4]+pos+4)
        if base+4+target-site!=0x52:
            continue
        # On this build the tracepoint name pointer immediately precedes the key.
        ptr,=struct.unpack_from('<Q',elf,offset((base+8+key)&~3)-8)
        matches.append(elf[offset(ptr):offset(ptr)+64].split(b'\0',1)[0].decode())
    if matches!=['sched_wakeup']:
        raise ValueError('No unique tracepoint mapping')
    return dict(kernel_sha256=digest,trace_sha256=hashlib.sha256(log).hexdigest(),
                function='ttwu_do_activate+0x112/0x1d0',tracepoint=matches[0],
                matched_left=len(left),matched_right=len(right),kernel_bytes='66 90',
                log_bytes='eb 50',phase='APK install before runtime readiness',
                exception='int3',panic='Fatal exception in interrupt')


if __name__=='__main__':
    print(json.dumps(diagnose(),indent=2))
