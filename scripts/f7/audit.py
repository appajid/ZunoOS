"""Audit F7 run evidence, frozen disk ancestry, GUI content and saved archive."""
from pathlib import Path
from PIL import Image
import csv, hashlib, json, os, re, subprocess, sys
os.umask(0o077)
root=Path('/Volumes/Macintosh HD2/ZunoOS/build/f7-r1')
large=Path('/Volumes/Seagate/ZunoOS-f7-r1')
def need(ok,why):
    if not ok: raise RuntimeError(why)
def digest(f):
    with f.open('rb') as stream: return hashlib.file_digest(stream,'sha256').hexdigest()
def read(f): return json.loads(f.read_bytes())
def region(f,box):
    with Image.open(f) as im:
        need(im.size==(1024,768),'screen dimensions')
        return im.convert('RGB').crop(box)
def icon(f):
    colors=region(f,(193,195,227,227)).getcolors(2000)
    return sum(n for n,rgb in colors if max(abs(x-y) for x,y in zip(rgb,(36,84,148)))<=2)
need(root.parents[2].is_mount() and large.parent.is_mount(),'mounts')
build,*labels=sys.argv[1:]
need(build.isdigit() and len(labels)==7 and all(re.fullmatch('[a-z0-9-]+',l) for l in labels),'Provide build and seven trials')
review=root/('build-'+build)
files=read(review/'artifacts.json')
partition=read(review/'readback.json')['dev']
parent=large/review.name/'preview.qcow2'
pack=large.parent/'ZunoOS-f6-r1/build-1/artifacts/zuno-fex-wine-1-arm64.squashfs'
pin=digest(pack)
need(pin=='99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba' and digest(parent)==files[parent.name]['sha256'],'frozen inputs')
member=hashlib.sha256(b'F6 7-Zip on ARM64\r\nSaved across cold boots\r\n').hexdigest()
rows=[]
def match(im,template):
    # Find an identical glyph row at any placement, then compare the full text.
    w,h=template.size
    needle=template.tobytes()
    buf=im.tobytes()
    pos=-1
    while True:
        pos=buf.find(needle[7*w*3:8*w*3],pos+1)
        if pos<0: return False
        y,x=divmod(pos//3,im.width)
        if pos%3==0 and im.crop((x,y-7,x+w,y-7+h)).tobytes()==needle: return True
for label,phase in zip(labels,('import','install','remove','absent','reinstall','restore','normal')):
    folder=root/'arm64'/label
    data=read(folder/'result.json')
    disk=large/'arm64'/(label+'.qcow2')
    need(data['phase']==phase and data['parent']==parent.stem and data['pack']==pin and data['label']==label,'identity')
    need(data['vcpus']==2 and data['ram']==2**30 and data['accel']=='hvf','profile')
    need(digest(disk)==data['disk'] and not disk.stat().st_mode&0o222,'disk hash')
    subprocess.run(['qemu-img','check','-q',disk],check=True)
    info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',disk]))
    need(Path(info['full-backing-filename'])==parent and not info.get('snapshots'),'cold chain')
    for block in json.loads(subprocess.check_output(['qemu-img','map','--output=json',disk])):
        need(block['depth'] or block['start']>=partition['offset']+partition['bytes'] or
             block['start']+block['length']<=partition['offset'],'unexpected B writes')
    parent=disk
    raw=(folder/'boot.log').read_text(errors='replace')
    need('HEALTHY slot=B version=1.3.16' in raw and raw.count('GRUB_SELECT slot=')==1 and
         'LOGIN_ACTIVE' in raw and 'reboot: Power down' in raw,'boot and powerdown')
    need(not re.search('ZUNO_RC=[1-9]|HEALTH_FAILED|Kernel panic|oom-kill:|Oops:|SQUASHFS error|EXT4-fs error',raw),'health')
    if phase in ('import','remove','absent','reinstall'):
        need(len(data['media'])=={'import':2,'reinstall':1}.get(phase,0),'attachment count')
        outcome={'remove':'removed','absent':'unavailable'}.get(phase,'staged')
        need(data['outcome']==outcome and (icon(folder/'initial.png')>250)==(phase=='remove'),'initial icon')
        need('Windows' in (folder/'settings.txt').read_text() and 'source=windows-support' in raw,'Settings entry')
        need(('ZUNO_FEX_READY sha256='+pin if phase=='remove' else 'ZUNO_FEX_ABSENT') in raw,'startup')
        markers=['ZUNO_F7_PANEL '+('active' if phase=='remove' else 'absent'),'ZUNO_F7_REVIEW','ZUNO_F7_CANCEL','F7_CANCEL_OK','ZUNO_F7_REVIEW']
        if phase in ('import','reinstall'):
            markers+=['ZUNO_FEX_IMPORTED','ZUNO_F7_INSTALL_DONE']
        elif phase=='remove':
            markers+=['ZUNO_F7_REMOVE_DONE']
            need(icon(folder/'removed.png')==0,'removed icon')
        else:
            markers+=['ZUNO_F7_MEDIA_REQUIRED']
        markers+=['ZUNO_F7_PANEL '+outcome,'F7_PACKAGE_OK' if outcome=='staged' else 'F7_PACKAGE_ABSENT','F7_SETTINGS_OK']
        pos=0
        for marker in markers:
            pos=raw.find(marker,pos)
            need(pos>=0,label+' '+marker)
            pos+=len(marker)
        if phase!='import':
            need(raw.count('F7_DATA_OK')==2 and raw.count(archive+'  work/zuno.zip')==2 and data['zip']==archive,'preservation')
            need(raw.count('a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931  7-Zip/7zFM.exe')==2,'installed executable')
        rows.append(dict(label=label,settings=outcome,change_check_s=data['change_s'],zip_sha256=data.get('zip','')))
        print(label,'PASS',flush=True)
        continue
    need(not data['media'] and 'ZUNO_FEX_IMPORTED' not in raw and 'ZUNO_FEX_READY sha256='+pin in raw,'local activation')
    need(icon(folder/'launcher.png')==data['launcher']>250,'icon')
    need('ZUNO_GUIDED ICON' in raw and 'ZUNO_WINDOWS LAUNCH' in raw,'app launch')
    text=(folder/(data['window']+'.txt')).read_text()
    need('Extract' in text and 'Test' in text,'toolbar')
    screen=region(folder/'inside.png',(0,0,1024,768))
    if phase=='install':
        need(icon(folder/'before.png')==0 and all('ZUNO_GUIDED '+t in raw for t in
             ('FILE_CLICK count=2','REVIEW','CONFIRMED','INSTALLED')),'guided workflow')
        reference=region(root.parent/"f6-r1/arm64/install-1/inside.png",(0,0,1024,768))
        name=reference.crop((129,262,187,274))
        address=reference.crop((130,123,230,139))
        archive=data['zip']
    else:
        need('ZUNO_GUIDED CONFIRMED' not in raw and 'ZUNO_WINDOWS INSTALLED' not in raw,'no reinstall')
    need(match(screen,name) and match(screen,address),'archive display '+label)
    if phase!='normal':
        detail=(folder/'archive.txt').read_text()
        need(data['zip']==archive and data['member']==member and archive+'  work/zuno.zip' in detail and member+'  ' in detail,'saved bytes')
        need(data['qa_script']==digest(Path(__file__).resolve().parents[1]/'f6/archive-test.sh') and 'F6_ARCHIVE_OK' in raw and
             detail.count('Everything is Ok')==(1 if phase=='install' else 2),'7-Zip checks')
        need(all(marker in raw for marker in ('F7_LOCAL_ONLY','F7_WAYLAND_OK','F7_IDLE','oom_kill 0','F7_CLOSED','F7_SAVED')),'CLI/GUI checks')
    else:
        need('debug-shell.service' not in raw and 'F7_CONSOLE' not in raw and 'F7_DONE_' not in raw,'ordinary boot')
    rows.append(dict(label=label,launch_check_s=data['launch_check_s'],prefix_kib=data.get('prefix_kib',''),
                     zip_sha256=data.get('zip',''),member_sha256=data.get('member',''),archive_display='match'))
    print(label,'PASS',flush=True)
if os.getenv('F7_SAVE')=='1':
    with (root/'metrics.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['label','settings','change_check_s','launch_check_s','prefix_kib','zip_sha256','member_sha256','archive_display'])
        w.writeheader()
        w.writerows(rows)
