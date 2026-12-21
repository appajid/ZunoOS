"""Cross-check F5 events against screenshots, runtime inputs and disk results."""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from PIL import Image

root=Path('/Volumes/Macintosh HD2/ZunoOS/build/f5-r1')
bulk=Path('/Volumes/Seagate/ZunoOS-f5-r1')
def check(ok, reason):
    if not ok: raise ValueError(reason)
def read(path):
    return json.loads(path.read_text())
def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def icon(folder,name):
    with Image.open(folder/(name+'.png')) as img:
        check(img.size==(1024,768),name)
        counts=img.convert('RGB').crop((193,195,227,227)).getcolors(2000)
        return sum(n for n,rgb in counts if max(abs(x-y) for x,y in zip(rgb,(36,84,148)))<=2)
def audit(folder):
    d=read(folder/'result.json')
    raw=(folder/'boot.log').read_bytes().replace(b'\r',b'').decode(errors='replace')
    check(d['label']==folder.name and d['version']=='1.3.16' and d['vcpus']==2 and
          d['ram']==2**30 and d['slot_b_unchanged'], 'VM profile')
    check(raw.count('GRUB_SELECT slot=')==1 and 'HEALTHY slot=B version=1.3.16' in raw,'slot')
    check(not re.search(r'oom-kill:|Kernel panic|Oops:|HEALTH_FAILED|SQUASHFS error|EXT4-fs error',raw),'health')
    for n,h in d['inputs'].items():
        check(digest(bulk/'payload'/n)==h,n)
    for n in ['zuno-shell','zuno-controls']:
        check(d['inputs'][n]+'  /usr/lib/zunoos/'+n in raw, n)
    for name in ['before','launcher','after','refreshed']:
        pixels=icon(folder,name)
        check(pixels==d[name] and (pixels>250)==(name=='launcher'),name)
    order=['F5_SETUP_COMPLETE','F5_CLEAN','ZUNO_GUIDED UNSUPPORTED','F5_TAMPER_REFUSED',
           'ZUNO_GUIDED REVIEW','F5_CANCELLED','ZUNO_GUIDED REVIEW','ZUNO_GUIDED CONFIRMED',
           'ZUNO_WINDOWS INSTALLED','ZUNO_GUIDED INSTALLED','F5_INSTALLED','ZUNO_GUIDED ICON',
           'ZUNO_WINDOWS LAUNCH','F5_WAYLAND_OK','F5_CLOSED','ZUNO_GUIDED REMOVE_REVIEW',
           'ZUNO_WINDOWS REMOVED remove-'+d['choice'],'ZUNO_GUIDED REMOVED','F5_REMOVED',
           'F5_DATA_'+d['choice'].upper(),'F5_IDLE','reboot: Power down']
    pos=-1
    for token in order:
        pos=raw.find(token,pos+1)
        check(pos>=0,token)
    check(raw.count('ZUNO_GUIDED FILE_CLICK count=2')==3,'double clicks')
    check('oom_kill 0' in raw and 'ZUNO_RC=1' not in raw,'guest status')
    check('a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931  7-Zip/7zFM.exe' in raw,'7-Zip digest')
    check(re.search(r'^Uid:\s+992\s+992\s+992\s+992',raw,re.M),'app UID')
    check('/run/zuno-windows/verified-installer.exe: OK' in raw,'staged installer')
    check(d['inputs']['7z2606-x64.exe']=='9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec','installer pin')
    check(hashlib.sha256(b'F5 workspace test').hexdigest()+'  keep-me.txt' in raw,'user fixture')
    check('322f1f080f1962ca3da4ff6487fcfe6aac9ad0283d3bc2734100fe801e7686a2  work/welcome.txt' in raw,'welcome')
    check(raw.count('ZUNO_GUIDED REVIEW')==2 and raw.count('ZUNO_GUIDED CONFIRMED')==1,'cancel then confirm')
    check(raw.count('ZUNO_GUIDED ICON')==1 and raw.count('ZUNO_GUIDED REMOVED')==1,'lifecycle')
    check(int(re.search(r'^(\d+)\s+\.\.$',raw,re.M)[1])==d['prefix_kib'],'footprint')
    for name in ('review','installed','launcher',d['screen'],'after','refreshed','files','before','remove'):
        with Image.open(folder/(name+'.png')) as image:
            check(image.size==(1024,768),'resolution')
            image.verify()
    text=(folder/(d['screen']+'.txt')).read_text()
    check('Extract' in text and 'Test' in text,'Wayland window')
    return dict(trial=d['label'],choice=d['choice'],install_s=d['install_s'],launch_check_s=d['launch_check_s'],
                prefix_kib=d['prefix_kib'],shared_files=int(re.search('SHARED_SYSTEM_FILES=(\\d+)',raw)[1]),icon_pixels=d['launcher'],after_pixels=d['refreshed'],boot=re.search('BOOT_ID=([a-f0-9-]+)',raw)[1])

if __name__=='__main__':
    results=[]
    for f in sorted((root/'arm64').glob('*/result.json')):
        row=audit(f.parent)
        results.append(row)
        print(row)
    if '--write' in sys.argv:
        check({r['choice'] for r in results}=={'keep','delete'},'both uninstall policies')
        check(len({r['boot'] for r in results})==len(results),'independent boots')
        check([r['trial'] for r in results]==read(root/'parent-readback.json')['children'],'overlay coverage')
        with (root/'metrics.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=results[0].keys())
            w.writeheader()
            w.writerows(results)
