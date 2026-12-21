"""Verify F4 from archived trial evidence and the single-file input on Seagate."""
import csv
import hashlib
import json
import re
import statistics
import sys
import zipfile
from pathlib import Path

from PIL import Image

root = Path('/Volumes/Macintosh HD2/ZunoOS/build/f4-r1')
bulk = Path('/Volumes/Seagate/ZunoOS-f4-r1')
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


def serial(folder):
    return (folder/'boot.log').read_bytes().replace(b'\r',b'').decode(errors='replace')


def audit(folder):
    d=read(folder/'result.json')
    raw=serial(folder)
    check(d['boot_id'] in raw and d['label']==folder.name and d['slot_b_unchanged'] and
          d['ram']==1024**3 and d['vcpus']==2 and d['version']=='1.3.16', 'profile')
    check(d['original']==source and d['inputs']['payload/single256.zip']==source and
          d['members']==1 and d['zram_mib']==512, 'input')
    for token in ('HEALTHY slot=B version=1.3.16','original-retention.cfg: OK','mixed.zip: OK',
                  'root/usr/lib/wine/wineserver64: OK','merged/lib/wine/wineserver64: OK',
                  'SWAPPINESS=100','[zstd]','CG_high=402653184','CG_max=805306368',
                  'FEX_USER_IDLE','F1_COMPLETE','reboot: Power down','F3_RESERVE_DEFER 524284',
                  '5518ad65f576b993c48da1878bda83a62f7a101d246aefab472379ca8800390c  editor/notepad++.exe',
                  'a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931  7-Zip/7zFM.exe',
                  'dc0493429fe28136fcb177a0e77c9875cbb3b0bff5f2f8eeba4df302e98cef76  7-Zip/7z.exe'):
        check(token in raw,token)
    check(raw.count('GRUB_SELECT slot=')==1 and raw.count('ZUNO_M8 LOGIN_ACTIVE')==1 and
          not re.search('oom-kill:|Kernel panic|Oops:|HEALTH_FAILED|SESSION_LOGOUT|SQUASHFS error|EXT4-fs error',raw),'boot')
    data={}
    for name in ('phases','pressure','archive-evidence'):
        data[name]=(folder/(name+'.txt')).read_text().strip()
        check(data[name] in raw, name+' serial')
    samples=data['pressure']
    rows=[line.split() for line in samples.splitlines() if line.startswith('F4_SAMPLE ')]
    t,avail,scans,oom,free,zram,gui,cli,editor=zip(*[[float(x) for x in row[1:]] for row in rows])
    reads=int(re.search(r'F4_READS=\s*(\d+)',samples)[1])
    check(len(rows)>=50 and t[-1]-t[0]>=60 and all(0<y-x<5 for x,y in zip(t,t[1:])), 'duration')
    check('234881024' in raw and all(gui) and all(editor) and sum(cli)>=1 and max(oom)==0 and reads>=3, 'coexistence')
    check(scans[-1]>scans[0] and min(avail)>0 and min(free)>0,'pressure')
    check(raw.count('vm_oom_kill=0')>=4 and d['after_kib']>statistics.median(avail),'recovery')
    check('F3_RESERVE_OFF' in raw and re.search(r'SwapTotal:\s+524284 kB',raw.split('F3_RESERVE_OFF')[-1]),'release')
    peak=int(re.search(r'^F3_RESERVE_PEAK (\d+)$',raw,re.M)[1])
    check(peak<=64*2**20 and len(re.findall(r'^F3_RESERVE_ON \d+ 268435456 67108864$',samples,re.M))==1,'reserve')
    markers=[line.split() for line in data['phases'].splitlines() if re.match('^[A-Za-z0-9_]+ ',line)]
    fields={row[0]:row[2:] for row in markers}
    stamp={row[0]:float(row[1]) for row in markers}
    expected=('PE_AMD64 EDIT PARTIAL REJECT_PARTIAL INTERRUPTED REFUSED WRITE_FAIL CLEAN '
              'START_out OK_out START_retry OK_retry DONE EDIT_CLOSED REOPEN EDIT_EXIT CLOSED')
    check(' '.join(row[0] for row in markers)==expected,'phase sequence')
    check(list(stamp.values())==sorted(stamp.values()), 'monotonic markers')
    check(t[0]<=stamp['PARTIAL']<stamp['DONE']<t[-1], 'pressure coverage')
    pid, length, blocks=map(int,fields['PARTIAL'])
    check(8192<=blocks<524288 and 0<length<=268435456 and
          re.fullmatch('[0-9a-f]{64}',fields['REJECT_PARTIAL'][0]) and
          fields['REJECT_PARTIAL'][0]!=member, 'incomplete member')
    check(fields['INTERRUPTED']==['137'] and fields['REFUSED']==['28'] and
          fields['WRITE_FAIL']==['2'] and fields['DONE']==['17'], 'error handling')
    evidence=data['archive-evidence']
    for dest in ('out','retry'):
        check(member+'  '+dest+'/single.bin' in evidence, dest+' hash')
        check(any(c and stamp['START_'+dest]<=x<=stamp['OK_'+dest] for x,c in zip(t,cli)), 'app overlap '+dest)
    check(source+'  work/mixed.zip' in evidence and evidence.count('Everything is Ok')==2,'ZIP integrity')
    check(evidence.count('SPACE small 33550336')==2 and 'Disk full.' in evidence, 'full target')
    killed=re.findall(r'signal_generate: sig=9 .*?comm=(\S+) pid=(\d+)',raw)
    check(killed==[('7z.exe',str(pid))], 'only deliberate kill '+str(killed))
    note='amber on cedar'
    note_hash=hashlib.sha256(note.encode()).hexdigest()
    saves=[float(x) for x in re.findall(r'^four.txt: OK\n(\d+\.\d+) ',raw,re.M)]
    check(len(saves)==3 and stamp['START_out']<=saves[0]<stamp['DONE'] and
          stamp['DONE']<=saves[1]<stamp['EDIT_CLOSED'] and
          stamp['REOPEN']<=saves[-1]<=stamp['EDIT_EXIT'] and d['note_sha256']==note_hash,'note')
    check(fields['EDIT']!=fields['REOPEN'],'fresh editor')
    for name in ('editor','saved','reopened','archive','return','last'):
        path=folder/d[name]
        text=' '.join(path.with_suffix('.txt').read_text().lower().split())
        with Image.open(path.with_suffix('.png')) as im:
            check(im.size==(1024,768),'screen')
            if name in ('archive','return','last'):
                check('extract' in text,'7-Zip GUI')
                pixels=im.convert('RGB').crop((110,174,468,235)).tobytes()
                check(hashlib.sha256(pixels).hexdigest()==listing,'7-Zip listing '+name)
            elif name=='editor':
                check('draft' in text,'initial editor text')
            else:
                # Compare all 14 characters, excluding the caret at x=166.
                # The editor's initial and restored window origins differ.
                pixels=im.convert('RGB')
                ref='0dd55565847a71c7d831b9de6ff997c406d3c34184bb448e7386a5ed34c3837f'
                check(any(hashlib.sha256(pixels.crop((65,y,166,y+15)).tobytes()).hexdigest()==ref
                          for y in (111,153)), 'editor text pixels '+name)
                if name=='reopened':
                    check(note in text,'reopened OCR')
    return dict(trial=folder.name,logical_bytes=length,allocated_bytes=blocks*512,
                retry_interrupted_s=round(stamp['OK_out']-stamp['START_out'],2),
                retry_full_s=round(stamp['OK_retry']-stamp['START_retry'],2),
                pressure_s=round(t[-1]-t[0],2), samples=len(t), both_gui=int(sum(a*b for a,b in zip(gui,editor))),
                with_cli=int(sum(cli)),read_passes=reads, min_available_mib=round(min(avail)/1024,1),
                min_free_swap_mib=round(min(free)/1024,1), service_peak_mib=round(d['during']['peak']/2**20,1),
                zram_pool_peak_mib=round(max(zram)/2**20,1),reserve_peak_mib=round(peak/2**20,2),
                after_mib=round(d['after_kib']/1024,1),note_sha256=note_hash)


if __name__=='__main__':
    validate_source()
    paths=sorted((root/'arm64').glob('*/result.json'))
    results=[]
    for path in paths:
        results.append(audit(path.parent))
        print(results[-1])
    if '--write' in sys.argv:
        disk=read(root/'parent-readback.json')
        check([r['trial'] for r in results]==disk['children'],'disk coverage')
        trials=[read(path) for path in paths]
        check(len(trials)>=2 and len({d['boot_id'] for d in trials})==len(trials), 'distinct boots')
        check(len({(d['index'],d['cms']) for d in trials})==1, 'same release')
        check(all(d['inputs']==trials[-1]['inputs'] for d in trials), 'consistent inputs')
        with (root/'metrics.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=results[0].keys())
            writer.writeheader()
            writer.writerows(results)
