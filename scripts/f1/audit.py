"""Reconcile F1 trial data against guest serial output and the original archive listing."""
from pathlib import Path
import csv
import hashlib
import json
import re
import statistics
import sys

from PIL import Image

root = Path(sys.argv[1] if len(sys.argv)>1 else 'build/f1-r1').resolve()
source = root.parent/'fex-wine-r1/arm64/slim1'
original = json.loads((source/'result.json').read_text())
boots = set()
trials = []
groups = {}
listing = Image.open(source/'archive.png').convert('RGB').crop((112,213,861,277))

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

check(hashlib.sha256(listing.tobytes()).hexdigest() ==
      '78b89e388a9c0f9bfb7daa6e8666c2ce9196936f747799f5b81c6ac0097c5a9f', 'reference image')

def listing_matches(file):
    image = Image.open(file).convert('RGB')
    raw = image.tobytes()
    needle = listing.crop((0,13,749,14)).tobytes()
    start = 0
    while (a := raw.find(needle, start)) >= 0:
        y, x = divmod(a//3, image.width)
        if a%3==0 and image.crop((x,y-13,x+749,y+51)).tobytes()==listing.tobytes():
            return True
        start = a + 1
    return False

def verify(folder):
    label = folder.name
    raw = (folder/'boot.log').read_bytes().replace(b'\r',b'').decode(errors='replace')
    boot, = re.findall(r'^BOOT_ID=([a-f0-9-]{36})$',raw,re.M)
    check(boot not in boots,label+' duplicate boot')
    boots.add(boot)
    check(raw.count('GRUB_SELECT slot=B')==1 and 'Running as unit: zuno-fex-gui.service' in raw, label)
    if label == 'off-0-1':
        check(not (folder/'result.json').exists() and (folder/'checkpoint.png').exists()
              and 'FOCUS_LEAVE' not in raw.split('Running as unit: zuno-fex-gui.service')[-1]
              and 'terminating on signal' in raw, 'baseline timeout trace')
        return dict(trial=label,status='focus timeout',boot=boot)
    d = json.loads((folder/'result.json').read_text())
    alg, high, _ = label.rsplit('-',2)
    check(d['boot_id']==boot and d['label']==label and d['algorithm']==alg and d['high_mib']==int(high)
          and d['slot_b_unchanged'] and d['version']=='1.3.16' and d['ram']==2**30 and d['vcpus']==2,label)
    check(all(d[k]==original[k] for k in ['index','zip','note','cms']),label+' input pins')
    check(listing_matches(folder/'archive.png'),label+' archive listing')
    for token in ('UNINSTALLED_DATA_RETAINED','FEX_USER_IDLE','F1_COMPLETE','reboot: Power down',
                  d['zip']+'  work/zuno.zip',d['note']+'  recovered/zuno.txt','7-Zip/7zFM.exe: OK',
                  '7-Zip/7z.exe: OK'):
        check(token in raw,label+' '+token)
    check(all(raw.count(t)>=2 for t in ['Everything is Ok','work/zuno.zip: OK','work/zuno.txt: OK']),label+' verify')
    check(raw.count('vm_oom_kill=0')==4 and not re.search(r'Kernel panic|Oops:|oom-kill:|HEALTH_FAILED|SQUASHFS error|EXT4-fs error',raw),label+' health')
    z = alg!='off'
    check(('media/zram.ko: OK' in raw)==z and ('SWAPPINESS=100' if z else 'SWAPPINESS=60') in raw
          and (not z or ('['+alg+']' in raw and '/dev/zram0' in raw)),label+' setup')
    totals = re.findall(r'^SwapTotal:\s+(\d+) kB',raw,re.M)
    check(totals==(['524284' if z else '0']*4),label+' swap size')
    batches = re.findall(r'^PID=.*?^F1_DONE_\d+', raw, re.M|re.S)
    check(len(batches)==2,label+' sample count')
    for phase,batch in zip(['open','settled'],batches):
        m = d[phase]
        for token in ['7zFM.exe','FEXServer','oom 0\n','oom_kill 0\n','CG_max=805306368\n',
                      'CG_high='+('max' if high=='0' else str(int(high)*2**20))+'\n']:
            check(token in batch,label+' '+token)
        for key,field in [('pss_kib','Pss'),('swap_pss_kib','SwapPss')]:
            check(sum(map(int,re.findall(' '+field+r':\s+(\d+)',batch)))==m[key],label+' '+key)
        for key,pattern in [('available_kib',r'MemAvailable:\s+'),('peak','CG_peak='),('current','CG_current='),
                            ('swap',r'CG_swap\.current='),('high','high '),('max','max '),('stall_us','full .*total=')]:
            check(int(re.search('^'+pattern+r'(\d+)',batch,re.M)[1])==m[key],label+' '+key)
        pool = re.findall(r'^ZRAM (\d+) (\d+) (\d+)',batch,re.M)
        check(len(pool)==int(z),label+' zram')
        measured = tuple(map(int,pool[0])) if pool else (0,0,0)
        check(measured==tuple(m[k] for k in ['zram_original','zram_compressed','zram_alloc']),label+' mm_stat')
        check(m['accounted_kib']==m['pss_kib']+measured[2]//1024,label+' accounting')
    m=d['settled']
    row=dict(trial=label,status='pass',boot=boot,focus_s=d['focus_s'],sample_s=m['sample_s'],
             pss_mib=m['pss_kib']/1024,zram_mib=m['zram_alloc']/2**20,accounted_mib=m['accounted_kib']/1024,
             available_mib=m['available_kib']/1024,peak_mib=m['peak']/2**20,full_stall_ms=m['stall_us']/1000,
             early_mib=d['open']['accounted_kib']/1024)
    groups.setdefault(label.rsplit('-',1)[0],[]).append(row)
    return row

for folder in sorted((root/'arm64').iterdir()):
    if folder.is_dir():
        trials.append(verify(folder))
stats={}
for group,rows in groups.items():
    stats[group]=dict(passed=len(rows),metrics={})
    for k in list(rows[0])[3:]:
        values=[r[k] for r in rows]
        stats[group]['metrics'][k] = [round(f(values),4) for f in (min,statistics.median,max)]
    print(group,len(rows),stats[group]['metrics'])
if '--write' in sys.argv:
    check(all(len(groups.get(g,[]))>=3 for g in ['off-0','zstd-384','lzo-rle-384']),'incomplete groups')
    disks = json.loads((root/'parent-readback.json').read_text())
    check(sorted(r['trial'] for r in trials if r['status']=='pass')==disks['children'],'child receipts')
    check(disks['readback']==original['readback'],'parent receipt')
    with (root/'trials.csv').open('w',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=max(trials,key=len).keys())
        writer.writeheader()
        writer.writerows(trials)
    (root/'summary.json').write_text(json.dumps(dict(metric_order=['min','median','max'],groups=stats,
        failures=[t for t in trials if t['status']!='pass']),indent=2)+'\n')
