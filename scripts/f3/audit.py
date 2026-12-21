"""Verify F3 from archived trial evidence and the single-file input on Seagate."""
import csv
import hashlib
import json
import re
import statistics
import sys
import zipfile
from pathlib import Path

from PIL import Image

root = Path('/Volumes/Macintosh HD2/ZunoOS/build/f3-r1')
bulk = Path('/Volumes/Seagate/ZunoOS-f3-r1')
source = 'f3eb3fda3622aab85ed41a23ad391f2fdc143f11fdb7e657c79227bbe1ee99e0'
member = 'f37aa1755df2d21d2d2653ea350b23054631f3dddd55534e19423aa39aef04d1'
listing = 'fd1d5946bd9a6999a84e4ead407f5e7b4184a32a1bf8db96db9fa4e577ef120b'


def read(path):
    return json.loads(path.read_text())


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate_source():
    meta = read(root/'single256.json')
    path = bulk/'payload/single256.zip'
    check(meta == dict(bytes=201901883, sha256=source, members={'single.bin':member}), 'fixture metadata')
    with path.open('rb') as stream:
        check(path.stat().st_size == meta['bytes'] and
              hashlib.file_digest(stream, 'sha256').hexdigest() == source, 'ZIP hash')
    with zipfile.ZipFile(path) as z:
        check(z.namelist() == ['single.bin'] and z.getinfo('single.bin').file_size == 256*2**20, 'member')
        with z.open('single.bin') as stream:
            check(hashlib.file_digest(stream, 'sha256').hexdigest() == member, 'payload')


def audit(folder):
    d = read(folder/'result.json')
    raw = (folder/'boot.log').read_bytes().replace(b'\r', b'').decode(errors='replace')
    check(d['mode'] == folder.name.split('-')[0] and d['mode'] in ('auto','direct'), 'mode')
    check(d['boot_id'] in raw and d['label']==folder.name and d['slot_b_unchanged'] and
          d['ram']==1024**3 and d['vcpus']==2 and d['version']=='1.3.16', 'profile')
    check(d['original']==source and d['inputs']['payload/single256.zip']==source and
          d['members']==1 and d['zram_mib']==512, 'workload')
    for tok in ('HEALTHY slot=B version=1.3.16','original-retention.cfg: OK','mixed.zip: OK',
                'root/usr/lib/wine/wineserver64: OK','merged/lib/wine/wineserver64: OK','SWAPPINESS=100','[zstd]','CG_high=402653184','CG_max=805306368','FEX_USER_IDLE',
                'F1_COMPLETE','reboot: Power down','CLOSED ','ZUNO_M152_SETTINGS_FOCUS index=1'):
        check(tok in raw,tok)
    check(raw.count('GRUB_SELECT slot=')==1 and raw.count('ZUNO_M8 LOGIN_ACTIVE')==1
          and not re.search('oom-kill:|Kernel panic|Oops:|HEALTH_FAILED|SESSION_LOGOUT|SQUASHFS error|EXT4-fs error',raw),'boot')
    check(not re.search(r'signal_generate: sig=9 .*comm=7z|Killed +FEX',raw),'Wine exit')
    times=d['phases']
    commands=['TEST','EXTRACT','CREATE','RETEST','RESTORE']
    check(list(times)==['TEST','EXTRACT','CHECK','CREATE','RETEST','RESTORE','COMPARE','DONE'], 'phases')
    for op,stamp in times.items():
        check(re.search(r'^'+op+r' '+format(stamp,'.2f').replace('.',r'\.')+'$',raw,re.M), op)
    check(all(b>a for a,b in zip(times.values(),list(times.values())[1:])), 'phase order')
    check(raw.count('Everything is Ok')==5 and source+'  work/mixed.zip' in raw and
          d['rebuilt']+'  work/roundtrip.zip' in raw and raw.count('single.bin: OK')==2, 'archive round trip')
    check([row['file'] for row in d['notes']]==['amber.txt','silver.txt','coral.txt'], 'note names')
    check(len(d['notes'])==3 and raw.count('FILE_ACTION kind=5 ok=1')==3,'Files')
    for row, expected in zip(d['notes'],('Amber under pressure','Silver on the lake','Coral in the sea')):
        check(row['file']+': OK' in raw and row['sha256']==hashlib.sha256(expected.encode()).hexdigest(),'saved text')
        check(expected in ' '.join((folder/row['file']).read_text().split()),'preview')
        check(0<row['save_s']<=2 and 0<row['open_s']<=2,'input latency')
    check(0<d['settings_s']<=2,'Settings focus')
    for name in ['archive','archive-return','amber','silver','coral','settings','desktop']:
        with Image.open(folder/(name+'.png')) as image:
            check(image.size==(1024,768),'screen')
            image.verify()
        if name.startswith('archive'):
            with Image.open(folder/(name+'.png')) as image:
                pixels = image.convert('RGB').crop((110,174,468,235)).tobytes()
                check(hashlib.sha256(pixels).hexdigest()==listing, 'archive address, name and sizes')
    samples=(folder/'pressure.txt').read_text()
    check(samples.strip() in raw, 'pressure log matches serial output')
    rows=[line.split() for line in samples.splitlines() if line.startswith('F3_SAMPLE ')]
    t,avail,scans,oom,free,zram,gui,cli=zip(*[[float(x) for x in row[1:]] for row in rows])
    reads=int(re.search(r'F3_READS=\s*(\d+)',samples)[1])
    check(len(rows)>=50 and t[-1]-t[0]>=60 and max(y-x for x,y in zip(t,t[1:]))<5,'duration')
    check('234881024' in raw and all(gui) and sum(cli)>=1 and max(oom)==0 and reads>=3,'resident GUI, CLI and OOM')
    check(scans[-1]>scans[0] and min(avail)>0 and min(free)<d['zram_mib']*1024,'pressure')
    check(raw.count('vm_oom_kill=0')>=4 and d['after_kib']>statistics.median(avail),'recovery')
    check(t[0]<=times['TEST']<times['DONE']<=t[-1],'archive load overlap')
    for marker in ('FILE_ACTION kind=5 ok=1','DOCUMENT_OPEN bytes=','ZUNO_M152_SETTINGS_FOCUS index=1'):
        stamps=[float(x) for x in re.findall(r'\[\s*([\d.]+)\] [^\n]*?'+marker,raw)]
        check(stamps and all(t[0]<=x<=t[-1] for x in stamps),'foreground under pressure '+marker)
    server=d['inputs']['payload/wineserver64']
    check(server=='2ba03e3f87e1e7e55094147fd784e4d99b13d84b0f090a8cc13880bb52190a0d', 'server')
    check('dirty_background_bytes:4194304' in raw and 'dirty_bytes:12582912' in raw,'writeback limits')
    inode=re.search(r'F3_SERVER_INODE=(\d+)',raw)[1]
    check(re.search(r'\s'+inode+r' +/run/fex/root/usr/lib/wine/wineserver64',raw),'server mapping')
    check(all(re.search('^'+op+' OK$',raw,re.M) for op in commands),'exit codes')
    check(all(a<b for a,b in zip(t,t[1:])) and any(
        c and times['EXTRACT']<=at<times['CHECK'] for at,c in zip(t,cli)), 'extraction under load')
    trigger = peak = 0
    if d['mode']=='auto':
        check('F3_PUBLICATION_GUARDS_OK' in raw and
              re.findall(r'^PUBLISHED (\w+)$',raw,re.M)==['out','restored'], 'safe publication')
        activation=re.findall(r'^F3_RESERVE_ON (\d+) 268435456 67108864$',samples,re.M)
        check(len(activation)==1 and 0<=int(activation[0])<196608, 'activation')
        trigger=int(activation[0])
        check(min(free)>0 and max(free)>trigger and
              re.search(r'^SwapTotal:\s+786424 kB$',raw,re.M), 'reserve capacity')
        check('F3_RESERVE_DEFER 524284' in raw and 'F3_RESERVE_OFF' in raw and
              re.search(r'^/dev/zram1\s+partition\s+262140\s+\d+\s+90$',raw,re.M), 'dynamic device')
        off=raw.split('F3_RESERVE_OFF')
        check(len(off)==2 and 'CLOSED ' in off[0] and 'FEX_USER_IDLE' in off[1] and
              re.search(r'SwapTotal:\s+524284 kB',off[1]) and '/dev/zram1' not in off[1], 'drain')
        peak=int(re.search(r'^F3_RESERVE_PEAK (\d+)$',raw,re.M)[1])
        # The reserve can stay unused if demand subsides after activation.
        check(0<=peak<=64*2**20 and (peak>0 or min(free)>=262140), 'reserve allocation')
    else:
        check('F3_RESERVE_ON' not in raw and '/dev/zram1' not in raw, 'baseline')
    return dict(trial=d['label'],trigger_kib=trigger,reserve_peak_mib=round(peak/2**20,2),
                extract_s=round(times['CHECK']-times['EXTRACT'],2),
                restore_s=round(times['COMPARE']-times['RESTORE'],2),
                duration_s=round(t[-1]-t[0],2),samples=len(t),
                zip_seconds=round(times['DONE']-times['TEST'],2),gui_cli_samples=int(sum(cli)),read_passes=reads,
                scanned_pages=int(scans[-1]-scans[0]),min_available_mib=round(min(avail)/1024,1),
                peak_zram_pool_mib=round(max(zram)/2**20,1),min_swap_free_kib=int(min(free)),
                peak_service_mib=round(d['during']['peak']/2**20,1),after_mib=round(d['after_kib']/1024,1),
                max_save_s=max(x['save_s'] for x in d['notes']),max_open_s=max(x['open_s'] for x in d['notes']),
                settings_s=d['settings_s'])


if __name__=='__main__':
    validate_source()
    records=[]
    paths=sorted((root/'arm64').glob('*/result.json'))
    for path in paths:
        print(path.parent.name, flush=True)
        records.append(audit(path.parent))
        print(records[-1])
    if '--write' in sys.argv:
        disk=read(root/'parent-readback.json')
        check([r['trial'] for r in records]==disk['children'],'disk coverage')
        check(set(paths)=={folder/'result.json' for folder in (root/'arm64').iterdir()
                            if folder.is_dir()}, 'incomplete trials')
        trials=[read(path) for path in paths]
        check(len({d['boot_id'] for d in trials})==len(trials), 'distinct boots')
        check(len({(d['index'],d['cms']) for d in trials})==1, 'same release')
        auto=[d for d in trials if d['mode']=='auto']
        check(len(auto)>=3 and any(d['mode']=='direct' for d in trials), 'trial coverage')
        check(any(r['reserve_peak_mib']>0 for r in records), 'no actual paging to reserve')
        check(all(d['inputs']==auto[-1]['inputs'] for d in auto), 'consistent inputs')
        with (root/'metrics.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)
