"""Confirm the reverse-order workflow again under concurrent QEMU load."""
from f14_common import *
import re,hashlib,sys
from PIL import Image
def shot(folder,tag):
    with Image.open(logs/folder/(tag+'.png')) as im:
        return im.convert('RGB')
def locate(im,template):
    w,h=template.size
    buf=im.tobytes()
    row=template.tobytes()[7*w*3:8*w*3]
    idx=-1
    while True:
        idx=buf.find(row,idx+1)
        if idx<0:return False
        y,x=divmod(idx//3,im.width)
        if idx%3==0 and im.crop((x,y-7,x+w,y-7+h)).tobytes()==template.tobytes():return True
ref=shot('save-4','saved').crop((66,129,197,144))
need(hashlib.sha256(ref.tobytes()).hexdigest()==read(hd/'verified.json')['text_pixels'],'reference')
archive=Image.open(hd.parent/'f6-r1/arm64/install-1/inside.png').convert('RGB')
first,second=sys.argv[1:]
rows={}
for label in (first,second):
    need(re.fullmatch('cold-[0-9]+',label) and label not in rows,'independent boots')
    d=logs/label
    r=read(d/'result.json')
    need(disk_check(disks/(label+'.qcow2'),disks/'save-4.qcow2')==r['disk'],'disk')
    trace=(d/'boot.log').read_text(errors='replace')
    ordered(trace,['GRUB_SELECT slot=A','ZUNO_FEX_READY sha256='+pin,'HEALTHY slot=A version=1.3.17','LOGIN_ACTIVE',
                   'ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH','ZUNO_F14 EDITOR_ICON','ZUNO_F14 LAUNCH','reboot: Power down'])
    need(not re.search('debug-shell.service|oom-kill:|Kernel panic|Failure to setup client|HEALTH_FAILED',trace),'health')
    need(locate(shot(label,'opened'),ref),'note')
    for tag in ('inside','zip-back'):
        for box in ((129,262,187,274),(130,123,230,139)):
            need(locate(shot(label,tag),archive.crop(box)),tag)
    times=[(d/(t+'.png')).stat().st_mtime for t in ('inside','opened','zip-back')]
    rows[label]=dict(record=r,times=times)
overlap=min(x['times'][1] for x in rows.values())-max(x['times'][0] for x in rows.values())
need(overlap>0,'overlap')
save(hd/'parallel.json',dict(rows=rows,overlap_s=round(overlap,2)))
print('Both guests reopened the text and archive. Concurrent interval',round(overlap,2))
