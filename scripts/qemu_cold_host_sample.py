"""Measure the benchmark's QEMU process on macOS without sampling other apps."""
import ctypes
import os

class Usage(ctypes.Structure):
    _fields_=[('uuid',ctypes.c_ubyte*16)]+[(k,ctypes.c_uint64) for k in
        ('user_ticks','system_ticks','wakeups','idle_wakeups','pageins','wired','resident',
         'footprint','start_absolute','exit_absolute')]

class Timebase(ctypes.Structure):
    _fields_=[('numer',ctypes.c_uint32),('denom',ctypes.c_uint32)]

base=Timebase()
if ctypes.CDLL('/usr/lib/libSystem.B.dylib').mach_timebase_info(ctypes.byref(base)) or not base.denom:
    raise RuntimeError('Cannot read the host timebase')

lib=ctypes.CDLL('/usr/lib/libproc.dylib',use_errno=True)
lib.proc_pid_rusage.argtypes=[ctypes.c_int,ctypes.c_int,ctypes.c_void_p]

def sample(pid,elapsed):
    usage=Usage()
    row=dict(elapsed_s=round(elapsed,3),host_load_1m=os.getloadavg()[0])
    if lib.proc_pid_rusage(pid,0,ctypes.byref(usage))==0:
        ticks=usage.user_ticks+usage.system_ticks
        row.update(qemu_cpu_s=ticks*base.numer/base.denom/1e9, qemu_cpu_ticks=ticks,
                   timebase=[base.numer,base.denom],
                   qemu_resident_bytes=usage.resident,qemu_pageins=usage.pageins)
    else:
        row['rusage_errno']=ctypes.get_errno()
    return row
