"""Recheck build identity, partition lineage, staged installer and guest content independently."""
from f14_common import *
import hashlib,re,sys
from PIL import Image
def text(file):
    return file.read_text(errors='replace')
def shot(phase,name):
    with Image.open(logs/phase/(name+'.png')) as im:return im.convert('RGB')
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

def preflight():
    b=bulk/'build-3'
    a=read(hd/'build-3/artifacts.json')
    preview=b/'preview.qcow2'
    frozen(preview,a['preview.qcow2']['sha256'])
    frozen(b/'artifacts/preview.squashfs',a['preview.squashfs']['sha256'])
    need(Path(json.loads(subprocess.check_output(['qemu-img','info','--output=json',preview]))['full-backing-filename'])==start,'builder ancestry')
    frozen(start,parent_sha)
    inputs=read(hd/'build-3/inputs.json')
    for rel,digest in inputs.items():
        need(sha(b/'inputs'/rel)==digest,'input '+rel)
        if rel.startswith(('controls/', 'hardware-native/')):
            need(sha(scripts.parent/rel)==digest,rel)
        elif not rel.startswith('editor-files/'):
            need(sha(scripts/'f14'/rel)==digest,rel)
    proof=read(logs/'prepare-3/result.json')
    assembly=text(hd/'build-3/assembly.log')
    inspection=text(logs/'prepare-3/inspection.log')
    ordered(assembly,['12 passed; 0 failed',a['preview.squashfs']['sha256'],proof['roots']['A']['partition_sha256']+'  /dev/vdb4','ASSEMBLY_OK','reboot: Power down'])
    altered=hashlib.sha256(b'X'+exe.read_bytes()[1:]).hexdigest()
    need(altered!=editor_sha and sha(exe)==editor_sha,'control hash')
    ordered(inspection,[proof['roots']['A']['partition_sha256']+'  /dev/vdb4',roots['B']['partition_sha256']+'  /dev/vdb5',
            'fex-wine.squashfs: OK','work/zuno.zip: OK','F14_BEFORE_EDITOR','npp.exe: OK',altered+'  altered.exe','F14_FIXTURES_STAGED','reboot: Power down'])
    need(disk_check(disks/'prepare-3.qcow2',preview)==proof['disk'],'state disk')
    save(hd/'build-3-preflight.json',dict(artifacts=a,original=parent_sha,inputs=len(inputs),altered=altered,prepared=proof))
    print('PASS preview, sources, both slots, baseline ZIP and negative control')
if sys.argv[1]=='preflight':
    preflight()
    sys.exit()
check=sys.argv[1]
need(re.fullmatch(r'check-\d+',check),'instrumented boot')
r=read(hd/'build-3-preflight.json')
parent=disks/'prepare-3.qcow2'
proof={}
for step in ('install-4','save-4','cold-4','cold-7',check):
    if step in ('cold-7',check):parent=disks/'save-4.qcow2'
    d=logs/step
    record=read(d/'result.json')
    need(record['parent']==str(parent),'parent')
    if step==check:
        fixture=disks/(step+'-fixture.qcow2')
        need(disk_check(fixture,parent)==record['fixture'],'diagnostic fixture')
        parent=fixture
    disk=disks/(step+'.qcow2')
    need(disk_check(disk,parent)==record['disk'],'disk lineage')
    parent=disk
    trace=text(d/'boot.log')
    need((record['vcpus'],record['ram'],record['unlocks'])==(2,1024**3,1),'resources')
    need(trace.count('GRUB_SELECT slot=')==1 and 'HEALTHY slot=A version=1.3.17' in trace and
        not re.search('HEALTH_FAILED|Oops:|Kernel panic|oom-kill:|Out of memory:|SQUASHFS error|EXT4-fs error|ZUNO_FEX_IMPORTED',trace),'health')
    need('reboot: Power down' in trace,'shutdown')
    need('Failure to setup client' not in trace and "Couldn't connect to FEXServer" not in trace,'server conflict')
    if step=='cold-7':ordered(trace,['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH','ZUNO_F14 EDITOR_ICON','ZUNO_F14 LAUNCH'])
    if step==check:ordered(trace,['ZUNO_F14 LAUNCH','/usr/lib/zunoos/f14-editor: OK','ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH'])
    if step!=check:need('debug-shell.service' not in trace,'ordinary boot')
    if step=='install-4':
        ordered(trace,['ZUNO_GUIDED FILE_CLICK count=2','ZUNO_GUIDED UNSUPPORTED','SEARCH bytes=0','ZUNO_GUIDED FILE_CLICK count=2',
                'ZUNO_GUIDED REVIEW','ZUNO_GUIDED CONFIRMED','/run/zuno-npp/verified.exe: OK','ZUNO_F14 INSTALLED','ZUNO_GUIDED INSTALLED'])
        need(trace.count('ZUNO_GUIDED CONFIRMED')==1 and trace.count('ZUNO_F14 INSTALLED')==1 and 'ZUNO_F14 LAUNCH' not in trace,'install only')
        need('unsupported' in text(d/'refusal.txt').lower(),'refusal message')
    else:
        ordered(trace,['ZUNO_F14 EDITOR_ICON','notepad++.exe: OK','ZUNO_F14 LAUNCH','reboot: Power down'])
        need(trace.count('ZUNO_F14 LAUNCH')==1 and 'ZUNO_F14 INSTALLED' not in trace,'launch')
    for tag in (['initial','launcher'] if step=='install-4' else ['initial']):
        im=shot(step,tag)
        def count(box,color):
            return sum(n for n,c in im.crop(box).getcolors(2000) if max(abs(a-b) for a,b in zip(c,color))<=2)
        need(count((193,195,227,227),(36,84,148))>250,'7-Zip tile')
        green=count((193,325,223,357),(26,125,74))
        need(green==0 if (step,tag)==('install-4','initial') else green>250,step+' editor icon')
    proof[step]=record
# Exclude the one-pixel caret at the start of the reopened line.
ref=shot('save-4','saved').crop((66,129,197,144))
need(len(ref.getcolors(2000))>3,'nonempty editor region')
for step,tag in [('cold-4','opened'),('cold-7','opened'),(check,'opened'),(check,'editor-back')]:
    need(locate(shot(step,tag),ref),'saved line '+step+tag)
reference=Image.open(hd.parent/'f6-r1/arm64/install-1/inside.png').convert('RGB')
for box in ((129,262,187,274),(130,123,230,139)):
    for step,tag in [(check,'inside'),('cold-7','inside'),('cold-7','zip-back')]:
        need(locate(shot(step,tag),reference.crop(box)),'ZIP path and member '+step+' '+tag)
files=text(logs/check/'files.txt')
for digest in [baseline['zip'],fm,editor_sha,hashlib.sha256(b'zuno f14 saved note').hexdigest()]:
    need(digest in files,'file readback')
save(hd/'verified.json',dict(profile='ARM64 QEMU F14 unsigned preview',check=check,readback=proof,
     text_pixels=hashlib.sha256(ref.tobytes()).hexdigest(),source=sha(hd/'build-3-preflight.json')))
print('PASS desktop UI, cold boot, archive, editor and both processes')
