"""Snapshot residency without faulting pages into the guest's Android image cache."""
import json

def sample():
    import ctypes
    import mmap
    import os
    from pathlib import Path
    
    libc = ctypes.CDLL(None, use_errno=True)
    records = {}
    for name in ('system.img','vendor.img'):
        path = Path('/usr/share/waydroid-extra/images') / name
        with path.open('rb') as src, mmap.mmap(src.fileno(), 0, flags=mmap.MAP_PRIVATE,
                                               prot=mmap.PROT_READ | mmap.PROT_WRITE) as view:
            length = len(view)
            pages = (length+mmap.PAGESIZE-1)//mmap.PAGESIZE
            vector = (ctypes.c_ubyte*pages)()
            address = ctypes.addressof(ctypes.c_char.from_buffer(view))
            if libc.mincore(ctypes.c_void_p(address), ctypes.c_size_t(length), vector):
                raise OSError(ctypes.get_errno(), 'mincore')
            runs = []
            for page, flags in enumerate(vector):
                if flags & 1:
                    if runs and sum(runs[-1]) == page: runs[-1][1] += 1
                    else: runs.append([page, 1])
            records[name] = dict(bytes=length, page_bytes=mmap.PAGESIZE, runs=runs)
    print(json.dumps(records,separators=(',',':')))

try:
    sample()
except (ImportError, OSError, ValueError) as error:
    print(json.dumps({"unavailable": str(error)}))
