#!/usr/bin/env python3
"""M2 test orchestration and analysis only; no third-party Python dependencies."""
import argparse, csv, hashlib, json, os, re, statistics, subprocess, time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

def payload(log):
    return '\n'.join(line.split(']: ', 1)[1] for line in log.splitlines()
                     if 'boot-evidence[' in line and ']: ' in line)

def scalar(text, key):
    values = re.findall(r'^' + re.escape(key) + r'=(\d+(?:\.\d+)?)$', text, re.M)
    if len(values) != 1:
        raise ValueError(f'expected exactly one {key}, got {values}')
    return float(values[0])

def parse_log(log, arch):
    text = payload(log)
    machine = {'arm64':'aarch64', 'amd64':'x86_64'}[arch]
    if f'ZUNOOS_BOOT_OK arch={machine}' not in text or '\nID=zunoos\n' not in text:
        raise ValueError('identity mismatch')
    if 'fsck not present' in log: raise ValueError('boot-time filesystem checker missing')
    if text.count('ZUNOOS_BOOT_EVIDENCE_END') != 1 or 'Kernel panic' in log:
        raise ValueError('incomplete or panicked run')
    tail = text.split('ZUNOOS_SERVICES\n', 1)[1].split('ZUNOOS_BOOT_EVIDENCE_END', 1)[0]
    if tail.strip():
        raise ValueError('failed systemd units: ' + tail)
    if text.index('PSS_KIB=') < text.index('SAMPLE_END=3'): raise ValueError('PSS scan must follow the RAM window')
    ready = scalar(text, 'READY_UPTIME_SECONDS')
    target = scalar(text, 'ActiveEnterTimestampMonotonic') / 1e6
    finish = scalar(text, 'FinishTimestampMonotonic') / 1e6
    userspace = scalar(text, 'UserspaceTimestampMonotonic') / 1e6
    if not 0 < userspace <= target <= ready + .1 or not 0 < finish <= ready + .1:
        raise ValueError('invalid boot timestamps')
    chunks = re.findall(r'^SAMPLE_BEGIN=(\d+)\n(.*?)^SAMPLE_END=\1$', text, re.M | re.S)
    if [x[0] for x in chunks] != ['1', '2', '3']:
        raise ValueError('expected three ordered complete samples')
    samples = []
    for number, block in chunks:
        mem = {key:int(value) for key, value in re.findall(r'^(\w+):\s+(\d+) kB$', block, re.M)}
        for key in ['MemTotal','MemAvailable','Cached','SReclaimable','Shmem','SUnreclaim','KernelStack','PageTables','Slab']:
            if key not in mem: raise ValueError('missing meminfo: ' + key)
        uptime = scalar(block, 'SAMPLE_UPTIME_SECONDS')
        if uptime - ready < 59.9: raise ValueError('sample taken before settling')
        if not 0 < mem['MemAvailable'] <= mem['MemTotal']: raise ValueError('invalid available RAM')
        cpu = re.search(r'^cpu\s+([\d ]+)$', block, re.M)
        if not cpu: raise ValueError('missing CPU counters')
        cpu = [int(x) for x in cpu[1].split()][:8]
        samples.append(dict(sample=int(number), uptime_seconds=uptime,
            used_estimate_mib=(mem['MemTotal']-mem['MemAvailable'])/1024,
            total_mib=mem['MemTotal']/1024, available_mib=mem['MemAvailable']/1024,
            cache_proxy_mib=(mem['Cached']+mem['SReclaimable']-mem['Shmem'])/1024,
            selected_kernel_mib=(mem['SUnreclaim']+mem['KernelStack']+mem['PageTables'])/1024,
            slab_mib=mem['Slab']/1024, cpu_ticks=cpu))
    for a,b in zip(samples, samples[1:]):
        if b['uptime_seconds']-a['uptime_seconds'] < 4.9: raise ValueError('sample interval too short')
    used = [s['used_estimate_mib'] for s in samples]
    if max(used)-min(used)>5: raise ValueError('idle memory drift exceeds 5 MiB')
    first,last=samples[0]['cpu_ticks'],samples[-1]['cpu_ticks']
    total=sum(last)-sum(first); idle=last[3]+last[4]-first[3]-first[4]
    if total <= 0 or not 0<=idle<=total: raise ValueError('invalid CPU deltas')
    return dict(arch=arch, console_target_seconds=target, startup_finish_seconds=finish,
        userspace_start_seconds=userspace, ready_guest_seconds=ready,
        idle_memory_mib=statistics.median(used),
        process_pss_mib=scalar(text,'PSS_KIB')/1024,
        mapped_processes=int(scalar(text,'PSS_MAPPED_PROCESSES')),
        skipped_processes=int(scalar(text,'PSS_SKIPPED_PROCESSES')),
        guest_idle_percent=100*idle/total, samples=samples)

def run_one(binary, evidence, arch, label):
    stem=evidence/f'{arch}-{label}'; serial=stem.with_suffix('.serial.log')
    result=stem.with_suffix('.result.log'); record=stem.with_suffix('.json')
    for p in [serial,result,record]:
        if p.exists(): raise FileExistsError(p)
    image=REPO/'build'/f'm2-{arch}'
    before=dict(host_loadavg=os.getloadavg(), monotonic=time.monotonic())
    with result.open('x') as output:
        completed=subprocess.run([str(binary),'boot',arch,str(image),str(serial)],stdout=output,stderr=subprocess.STDOUT,timeout=210)
    if completed.returncode: raise RuntimeError(f'boot failed: {result}')
    row=parse_log(serial.read_text(),arch)
    match=re.search(r'ready_host_seconds=([\d.]+) measurement_wall_seconds=([\d.]+)',result.read_text())
    if not match: raise ValueError('missing host timing')
    row.update(label=label, ready_host_seconds=float(match[1]), measurement_wall_seconds=float(match[2]),
        host_loadavg_before=before['host_loadavg'],host_loadavg_after=os.getloadavg(),
        log_sha256=hashlib.sha256(serial.read_bytes()).hexdigest())
    record.write_text(json.dumps(row,indent=2)+'\n')
    print(f"PASS {arch} {label}: target {row['console_target_seconds']:.3f}s, idle {row['idle_memory_mib']:.2f} MiB",flush=True)
    return row

def summarize(evidence):
    rows=[json.loads(p.read_text()) for p in sorted(evidence.glob('*.json')) if re.match(r'(arm64|amd64)-run[123]\.json$',p.name)]
    if len(rows)!=6: raise ValueError(f'need six measured runs, got {len(rows)}')
    for row in rows:
        stem=evidence/f"{row['arch']}-{row['label']}"
        raw=stem.with_suffix('.serial.log').read_bytes()
        if hashlib.sha256(raw).hexdigest()!=row['log_sha256']: raise ValueError('serial evidence hash mismatch')
        checked=parse_log(raw.decode(),row['arch'])
        if any(row[key]!=value for key,value in checked.items()): raise ValueError('record does not match serial evidence')
        result=stem.with_suffix('.result.log').read_text()
        host=re.search(r'ready_host_seconds=([\d.]+) measurement_wall_seconds=([\d.]+)',result)
        if not host or row['ready_host_seconds']!=float(host[1]) or row['measurement_wall_seconds']!=float(host[2]): raise ValueError('host timing record mismatch')
    summary={}
    for arch in ['amd64','arm64']:
        subset=[r for r in rows if r['arch']==arch]
        if {r['label'] for r in subset}!={'run1','run2','run3'}: raise ValueError('missing repeated run')
        summary[arch]={key:dict(min=min(r[key] for r in subset),median=statistics.median(r[key] for r in subset),max=max(r[key] for r in subset)) for key in ['console_target_seconds','startup_finish_seconds','ready_host_seconds','idle_memory_mib','process_pss_mib','guest_idle_percent']}
    (evidence/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    with (evidence/'runs.csv').open('w',newline='') as f:
        keys=['arch','label','console_target_seconds','startup_finish_seconds','ready_host_seconds','idle_memory_mib','process_pss_mib','guest_idle_percent']
        writer=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
    return summary

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['run','summarize']);parser.add_argument('--output',type=Path);args=parser.parse_args()
    evidence=args.output.resolve() if args.output else REPO/'evidence'/'m2';evidence.mkdir(parents=True,exist_ok=True)
    if args.action=='run':
        binary=REPO/'target'/'release'/'zuno'
        for label in ['warmup','run1','run2','run3']:
            for arch in ['arm64','amd64']: run_one(binary,evidence,arch,label)
    print(json.dumps(summarize(evidence),indent=2))
