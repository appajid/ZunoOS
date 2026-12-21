"""Replay one real serial trace. Negative controls are in-memory only."""
from pathlib import Path
import re,runpy,sys
c=runpy.run_path(str(Path(__file__).with_name('check-kernel-load-1316.py')))
def controls(label):
    trace=(c['out']/label/'boot.log').read_text(errors='replace')
    start,end=[float(re.search(r'\[\s*([0-9.]+)\][^\n]*'+k,trace)[1]) for k in ('ZUNO_APK_START task=install','ZUNO_APK_LAUNCHED')]
    verify=c['check_load']
    verify(trace,start,end)
    bad={'panic':trace+'\nKernel panic - not syncing:', 'oops':trace+'\nOops: int3',
        'I/O error':trace+'\nBuffer I/O error on dev vda', 'worker failure':trace.replace('SOAK_COMPLETE','STOP'),
        'lost I/O pass':re.sub(r'PASS_IO [\d.]+ 2\b','',trace,count=1),
        'lost sample':re.sub(r'LOAD [\d.]+ 0 \d+ \d+ \d+ \d+ \d+','',trace,count=1),
        'OOM counter':re.sub(r'(LOAD [\d.]+ \d+ \d+ \d+) 0 ',r'\g<1> 1 ',trace),
        'no page scans':re.sub(r'(LOAD [\d.]+ \d+ \d+) \d+ ',r'\g<1> 0 ',trace),
        'no block reads':re.sub(r'(LOAD [\d.]+ \d+ \d+ \d+ \d+) \d+ ',r'\g<1> 0 ',trace)}
    for reason,data in bad.items():
        if data==trace:
            raise ValueError('Invalid control '+reason)
        try:
            verify(data,start,end)
        except (ValueError,RuntimeError,AssertionError):
            continue
        raise AssertionError('Accepted '+reason)
    return list(bad)
if __name__=='__main__':
    print(controls(sys.argv[1]))
