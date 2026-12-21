"""Correlate the original two interleaved oops headers without double-counting a register dump."""
import json, re, runpy
from pathlib import Path

scripts=Path(__file__).resolve().parent
old=runpy.run_path(str(scripts/'diagnose-1315-panic.py'))
source=old['build']/'android-registration-1315-r1/amd64/fresh-1/boot.log'

def unique_t(log,word):
    rows=[float(t) for t in re.findall(r'\[\s*([0-9.]+)\][^\n]*?'+re.escape(word),log)]
    if len(rows)!=1:
        raise ValueError('Ambiguous event '+word)
    return rows[0]

def analyze():
    result=old['diagnose']()
    raw=source.read_text(errors='replace')
    crash=raw[raw.index('ZUNO_APK_START task=install'):raw.index('Kernel panic - not syncing:')]
    headers=re.findall(r'\[\s*([0-9.]+)\] Oops: int3: 0000 \[#(\d+)\]',crash)
    cpus=re.findall(r'\] CPU: (\d+) UID: \d+ PID: \d+ Comm: (\S+)',crash)
    if [n for t,n in headers]!=['1','2'] or len(cpus)!=2:
        raise ValueError('Unexpected fault sequence')
    # The second header interleaves with the end of the first trace. The repeated
    # RIP after end trace does not prove the instruction address of CPU 2.
    first,tail=crash.split('---[ end trace',1)
    for label in ['RIP','Code','RSP','RAX','RDX','RBP','R10','R13']:
        def field(block):
            return re.search(r'\] '+label+r': ([^\n]+)',block)[1].strip()
        if field(first)!=field(tail):
            raise ValueError('Unexpected second register context '+label)
    if first.index('CPU: 1')>first.index('ttwu_do_activate') or tail.index('CPU: 2')<tail.index('ttwu_do_activate'):
        raise ValueError('Header interleave changed')
    paths=['try_to_wake_up','wake_page_function','folio_end_read','__read_end_io','blk_done_softirq']
    if not all(p+'+' in first for p in paths):
        raise ValueError('Read completion stack changed')
    install=unique_t(raw,'ZUNO_APK_START task=install')
    fault=float(headers[0][0])
    panic=unique_t(raw,'Kernel panic - not syncing:')
    result.update(installer_start_s=install,first_fault_s=fault,panic_s=panic,
        install_to_fault_s=round(fault-install,6),header_gap_ms=round(1000*(float(headers[1][0])-fault),3),
        contexts=cpus,first_stack=paths,second_independent_instruction_location='unknown',
        repeated_register_context=True,original_phase='Android initialization before readiness and registration',
        second_dump_note='The repeated register context follows the end-of-trace marker and interleaves with the second CPU label.')
    return result

if __name__=='__main__':
    print(json.dumps(analyze(),indent=2))
