"""Cross-check boot evidence, memory pressure, foreground input and archive round trips."""
from pathlib import Path
import sys, re, json, csv, hashlib, statistics, zipfile
from PIL import Image

root=Path('/Volumes/Macintosh HD2/ZunoOS/build/f2-r1')
bulk=Path('/Volumes/Seagate/ZunoOS-f2-r1')
read=lambda path:json.loads(path.read_text())
def check(ok, reason):
    if not ok: raise ValueError(reason)
def validate_source(size):
    meta=read(root/f'mixed{size}.json')
    path=bulk/'payload'/f'mixed{size}.zip'
    with path.open('rb') as stream:
        check(hashlib.file_digest(stream,'sha256').hexdigest()==meta['sha256'],'source ZIP')
    with zipfile.ZipFile(path) as z:
        check(z.namelist()==list(meta['members']) and sum(x.file_size for x in z.infolist())==size*2**20,'member list')
        for item,digest in meta['members'].items():
            check(hashlib.sha256(z.read(item)).hexdigest()==digest,item)
    return meta

def listing(path):
    # Address, file names and sizes for the 16 common rows. Packed sizes vary.
    ref=Image.open(root/'arm64/64-13/archive.png').convert('RGB').crop((110,174,366,485))
    check(hashlib.sha256(ref.tobytes()).hexdigest()=='ee5abb21288ccc964fa9fbd6f473c3b01d878af248b04903c4e7585030d43577','reference')
    current=Image.open(path).convert('RGB')
    pixels=current.tobytes()
    row=ref.crop((0,48,256,49)).tobytes()
    i=pixels.find(row)
    while i>=0:
        y,x=divmod(i//3,current.width)
        if i%3==0 and current.crop((x,y-48,x+256,y-48+311)).tobytes()==ref.tobytes():
            return True
        i=pixels.find(row,i+1)
    return False

def audit(folder, meta):
    d=read(folder/'result.json')
    raw=(folder/'boot.log').read_bytes().replace(b'\r',b'').decode(errors='replace')
    check(d['boot_id'] in raw and d['label']==folder.name and d['slot_b_unchanged'] and
          d['ram']==1024**3 and d['vcpus']==2 and d['version']=='1.3.16','profile')
    for tok in ('HEALTHY slot=B version=1.3.16','original-retention.cfg: OK','mixed.zip: OK',
                'root/usr/lib/wine/wineserver64: OK','merged/lib/wine/wineserver64: OK','SWAPPINESS=100','[zstd]','CG_high=402653184','CG_max=805306368','FEX_USER_IDLE',
                'F1_COMPLETE','reboot: Power down','CLOSED ','ZUNO_M152_SETTINGS_FOCUS index=1'):
        check(tok in raw,tok)
    check(raw.count('GRUB_SELECT slot=')==1 and raw.count('ZUNO_M8 LOGIN_ACTIVE')==1
          and not re.search('oom-kill:|Kernel panic|Oops:|HEALTH_FAILED|SESSION_LOGOUT|SQUASHFS error|EXT4-fs error',raw),'boot')
    check(not re.search(r'signal_generate: sig=9 .*comm=7z|Killed +FEX',raw),'Wine exit')
    times=d['phases']
    batched='EXTRACT_0' in times
    def jobs(name):
        if not batched: return [name]
        return [f'{name}_{i}' for i in range(0,len(meta['members']),16)]
    commands=['TEST',*jobs('EXTRACT'),'CREATE','RETEST',*jobs('RESTORE')]
    check(raw.count('Everything is Ok')==len(commands) and d['original']==meta['sha256'] and
          d['original']+'  work/mixed.zip' in raw and d['rebuilt']+'  work/roundtrip.zip' in raw,'7-Zip')
    check(all(raw.count(n+': OK')==2 for n in meta['members']),'extracted hashes')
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
    check(all(listing(folder/(name+'.png')) for name in ('archive','archive-return')),'archive pixels')
    samples=(folder/'pressure.txt').read_text()
    rows=[line.split() for line in samples.splitlines() if line.startswith('F2_SAMPLE ')]
    t,avail,scans,oom,free,zram,gui,cli=zip(*[[float(x) for x in row[1:]] for row in rows])
    reads=int(re.search(r'F2_READS=\s*(\d+)',samples)[1])
    check(len(rows)>=50 and t[-1]-t[0]>=60 and max(y-x for x,y in zip(t,t[1:]))<5,'duration')
    check('234881024' in raw and all(gui) and sum(cli)>=1 and max(oom)==0 and reads>=3,'resident GUI, CLI and OOM')
    check(scans[-1]>scans[0] and min(avail)>0 and min(free)<d['zram_mib']*1024,'pressure')
    check(raw.count('vm_oom_kill=0')>=4 and d['after_kib']>statistics.median(avail),'recovery')
    times=d['phases']
    check(list(times)==['TEST',*jobs('EXTRACT'),'CHECK','CREATE','RETEST',*jobs('RESTORE'),'COMPARE','DONE'],'phases')
    check(t[0]<=times['TEST']<times['DONE']<=t[-1],'archive load overlap')
    for marker in ('FILE_ACTION kind=5 ok=1','DOCUMENT_OPEN bytes=','ZUNO_M152_SETTINGS_FOCUS index=1'):
        stamps=[float(x) for x in re.findall(r'\[\s*([\d.]+)\] [^\n]*?'+marker,raw)]
        check(stamps and all(t[0]<=x<=t[-1] for x in stamps),'foreground under pressure '+marker)
    server=d['inputs']['payload/wineserver64']
    if server=='2ba03e3f87e1e7e55094147fd784e4d99b13d84b0f090a8cc13880bb52190a0d':
        check('dirty_background_bytes:4194304' in raw and 'dirty_bytes:12582912' in raw,'writeback limits')
        inode=re.search(r'F2_SERVER_INODE=(\d+)',raw)[1]
        check(re.search(r'\s'+inode+r' +/run/fex/root/usr/lib/wine/wineserver64',raw),'server mapping')
        check(all(re.search('^'+op+' OK$',raw,re.M) for op in commands),'exit codes')
        revision=3 if batched else 2
    else:
        check(server=='9e9498c8cd5ac7d285684f24b99fb8faaeb9d719b3156642b5a3f6f927ed9345','unknown server')
        revision=1
    return dict(trial=d['label'],revision=revision,members=d['members'],duration_s=round(t[-1]-t[0],2),samples=len(t),
                zip_seconds=round(times['DONE']-times['TEST'],2),gui_cli_samples=int(sum(cli)),read_passes=reads,
                scanned_pages=int(scans[-1]-scans[0]),min_available_mib=round(min(avail)/1024,1),
                peak_zram_pool_mib=round(max(zram)/2**20,1),min_swap_free_kib=int(min(free)),
                peak_service_mib=round(d['during']['peak']/2**20,1),after_mib=round(d['after_kib']/1024,1),
                max_save_s=max(x['save_s'] for x in d['notes']),max_open_s=max(x['open_s'] for x in d['notes']),
                settings_s=d['settings_s'])

if __name__=='__main__':
    records=[]
    validated={i:validate_source(i) for i in (64,256)}
    for path in sorted((root/'arm64').glob('*/result.json')):
        size=int(path.parent.name.split('-')[0])
        report=audit(path.parent,validated[size])
        records.append(report)
        print(report)
    if '--write' in sys.argv:
        disk=read(root/'parent-readback.json')
        check({r['members'] for r in records if r['revision']==3}=={16,64},'final build coverage')
        check(sorted(r['trial'] for r in records)==disk['children'],'disk coverage')
        ids=[read(root/'arm64'/r['trial']/'result.json')['boot_id'] for r in records]
        check(len(set(ids))==len(ids) and {r['members'] for r in records}=={16,64},'independent boots')
        with (root/'metrics.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)
