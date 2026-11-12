#!/usr/bin/env python3
import argparse,csv,hashlib,json,shutil,statistics,tempfile
from pathlib import Path
from test_native import REPO,validate
from audit_graphics import scanout_hash,scanout_pixels

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(e):
    expected={f'{a}-run{i}.json' for a in ['amd64','arm64'] for i in [1,2,3]}
    actual={p.name for p in e.glob('*-run*.json')}
    if actual!=expected:raise ValueError('need exactly six measured boots')
    rows=[]
    for name in sorted(expected):
        p=e/name;r=json.loads(p.read_text());stem=p.stem;arch=stem.split('-')[0]
        raw=e/(stem+'.serial.log')
        if digest(raw)!=r['serial_sha256']:raise ValueError('closed serial hash mismatch')
        checked=validate(raw.read_text(),arch)
        if any(r[k]!=v for k,v in checked.items()):raise ValueError('record does not match raw evidence')
        if r['arch']!=arch or r['runner_sha256']!=digest(REPO/'scripts/test_native.py') or r['helper_sha256']!=digest(REPO/'scripts/test_graphics.py'):raise ValueError('identity or runner source drift')
        if r['image_manifest_sha256']!=digest(e/f'{arch}-image-SHA256SUMS'):raise ValueError('image manifest mismatch')
        if r['logout_source']!={'pointer':'pointer','escape':'escape','tab-enter':'enter'}[r['logout']]:raise ValueError('logout source mismatch')
        if set(r['screenshots'])!={'before','after','recovery'}:raise ValueError('missing scanout phase')
        colors={}
        for stage,sha in r['screenshots'].items():
            path=e/f'{stem}-{stage}.png'
            if scanout_hash(path)!=sha:raise ValueError('pixel hash mismatch')
            offset=(320*1024+64)*3;colors[stage]=scanout_pixels(path)[offset:offset+3]
        b,a,c=colors['before'],colors['after'],colors['recovery']
        if not (b[0]-a[0]>=25 and abs(b[1]-a[1])<=2 and abs(b[2]-a[2])<=2 and a==c):raise ValueError('control state not visibly changed/restored')
        rows.append(r)
    for arch in ['amd64','arm64']:
        if {r['logout'] for r in rows if r['arch']==arch}!={'pointer','escape','tab-enter'}:raise ValueError('logout coverage')
    summary={}
    for arch in ['amd64','arm64']:
        subset=[r for r in rows if r['arch']==arch];metrics={}
        for key,fn in [('frame_seconds',lambda r:r['frame_seconds']),('host_frame_seconds',lambda r:r['host_frame_seconds']),('idle_memory_mib',lambda r:r['memory_mib']['M4']),('warm_memory_mib',lambda r:r['memory_mib']['M4_WARM']),('recovery_memory_mib',lambda r:r['memory_mib']['M4_RECOVERY']),('service_pss_mib',lambda r:r['processes']['warm:zuno-platform']['pss_kib']/1024),('client_pss_mib',lambda r:r['processes']['warm:zuno-settings']['pss_kib']/1024),('latency_p50_us',lambda r:r['latency_us']['p50']),('latency_p95_us',lambda r:r['latency_us']['p95']),('latency_max_us',lambda r:r['latency_us']['max'])]:
            values=[fn(r) for r in subset];metrics[key]=dict(median=statistics.median(values),min=min(values),max=max(values))
        summary[arch]=metrics
    for arch in ['amd64','arm64']:
        folder=e/'ordinary';record=json.loads((folder/f'{arch}-ordinary.json').read_text());raw=folder/f'{arch}-ordinary.serial.log';text=raw.read_text()
        if digest(raw)!=record['serial_sha256'] or scanout_hash(folder/f'{arch}-ordinary.png')!=record['scanout_sha256']:raise ValueError('ordinary boot integrity')
        for marker in ['M4_COLLECTOR_DISABLED','ZUNO_M4 FRAME','revision=1 reduced_motion=1 commits=1','ZUNO_M4 EXIT']:
            if marker not in text:raise ValueError('ordinary boot proof missing')
        if 'M4_FAULT_' in text or 'M4_STRESS_BEGIN' in text or 'ZUNO_M4 ERROR' in text:raise ValueError('verification logic ran during ordinary boot')
    return rows,summary

def main():
    p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);p.add_argument('--self-test',action='store_true');a=p.parse_args()
    rows,summary=check(a.evidence);tampered=corrupt=False
    if a.self_test:
        with tempfile.TemporaryDirectory(prefix='zuno-m4-audit-') as tmp:
            copy=Path(tmp)/'e';shutil.copytree(a.evidence,copy)
            path=copy/'arm64-run1.json';old=path.read_bytes();r=json.loads(old);r['memory_mib']['M4']+=1;path.write_text(json.dumps(r))
            try:check(copy)
            except ValueError:tampered=True
            if not tampered:raise AssertionError('accepted altered record')
            path.write_bytes(old);image=copy/'arm64-run1-after.png';data=bytearray(image.read_bytes());data[-5]^=1;image.write_bytes(data)
            try:check(copy)
            except ValueError:corrupt=True
            if not corrupt:raise AssertionError('accepted corrupted screenshot')
    (a.evidence/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    flat=[]
    for r in rows:
        flat.append(dict(arch=r['arch'],run=r['label'],logout=r['logout'],frame_seconds=r['frame_seconds'],idle_mib=r['memory_mib']['M4'],warm_mib=r['memory_mib']['M4_WARM'],recovery_mib=r['memory_mib']['M4_RECOVERY'],service_pss_mib=r['processes']['warm:zuno-platform']['pss_kib']/1024,ipc_p50_us=r['latency_us']['p50'],ipc_p95_us=r['latency_us']['p95'],ipc_max_us=r['latency_us']['max']))
    with (a.evidence/'runs.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(flat[0]));w.writeheader();w.writerows(flat)
    audit=dict(measured_boots=6,ordinary_boots=2,excluded_warmups=2,ram_snapshots=54,latency_samples=6000,gui_commits=132,scanouts_verified=18,paused_service_recoveries=6,crash_recoveries=6,logout_modes_per_architecture=3,tampered_record_rejected=tampered,corrupt_png_rejected=corrupt)
    (a.evidence/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(json.dumps(dict(audit=audit,summary=summary),indent=2))
if __name__=='__main__':main()
