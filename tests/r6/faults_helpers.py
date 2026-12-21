from lab import *;import dbgcfg
M=1<<20
def boot_edit(a,d,fn):
    raw=W/f'be-{a}.raw';dbgcfg.get(d,130*M,64*M,raw);m=W/f'be-{a}';m.mkdir(exist_ok=True);subprocess.run(['mount','-o','loop',raw,m],check=True)
    try:fn(m)
    finally:subprocess.run(['umount',m],check=True)
    dbgcfg.put(d,raw,130*M)
