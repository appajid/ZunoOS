"""Check x86 Windows editor on a new child of the guided 7-Zip install."""
from f17_common import *
from f16_common import get
from test_desktop import chord
api=runpy.run_path(str(scripts/'check-1314-fresh-apps.py'))
desk=api['qa']['desktop']
observe=api['qa']['observe']
marker='copper river maple forest'
def flow(ui):
    q=ui.q
    time.sleep(2)
    api['apps'](ui)
    api['qa']['launcher_icon'](ui,False,True,'zip-present')
    if phase=='editor':
        ui.event('M11_PREPARED',lambda:ui.click(110,340),420)
        ui.snap('prepared')
        time.sleep(2)
    ui.event('M11_GUI_LAUNCH action=launch',lambda:ui.click(248,340),180)
    observe(ui,'editor-open',lambda t:'windows editor test' in t or 'encoding' in t and 'search' in t,135)
    time.sleep(1)
    chord(q,'ctrl','a')
    if phase=='editor':
        # Submit up and down together to prevent host stalls extending key holds.
        for c in marker:
            q.execute('send-key',{'keys':[{'type':'qcode','data':'spc' if c==' ' else c}],'hold-time':30})
            time.sleep(.19)
        q.key('ret')
        time.sleep(.7)
        chord(q,'ctrl','alt','s')
    else:chord(q,'ctrl','o')
    time.sleep(3)
    ui.snap('dialog')
    chord(q,'ctrl','a')
    ui.type_text('D')
    chord(q,'shift','semicolon')
    q.key('backslash')
    ui.type_text('saved-note.txt')
    q.key('ret')
    time.sleep(3)
    chord(q,'ctrl','end')
    # OCR the title and text separately. The full desktop includes menu text.
    from PIL import Image
    import io
    def line(im,box):
        buf=io.BytesIO()
        clip=im.crop(box).convert('L')
        clip.resize((3*clip.width,3*clip.height)).save(buf,'PNG')
        return subprocess.check_output(['tesseract','stdin','stdout','--psm','7'],input=buf.getvalue(),stderr=subprocess.DEVNULL).decode().strip().lower()
    def observed(t):
        with Image.open(out/'document.png') as im:
            top=next((y for y in range(1,95) if im.getpixel((500,y))[:3]==(50,150,250)),None)
            if top is None:return False
            title=line(im,(22,top+3,298,top+23))
            body=line(im,(62,top+97,418,top+113))
        (out/'lines.txt').write_text(title+'\n'+body+'\n')
        return (marker in t or body==marker) and ('saved' in t or 'saved-note' in title)
    observe(ui,'document',observed,55)
    ui.event('M11_GUI_EXIT action=launch',lambda:chord(q,'alt','f4'),120)
    time.sleep(3)
    ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(353,719))
for label in sys.argv[1:]:
    phase,num=label.split('-')
    need(num.isdigit() and phase in ('editor','readback'),'label')
    parent=get(disks,logs,'seed' if phase=='editor' else 'editor')
    out=logs/label
    print('Starting',label)
    desk['exercise']('amd64','7zip',label,str(parent.with_suffix('')),'reboot',location=(bulk,hd),workflow=flow,expected_slot='B',expected_version='1.3.16',memory_mib=1536,control_root=bulk,screenshot_dir=out,home_shutdown=True)
    trace=(out/'boot.log').read_text(errors='replace')
    ordered(trace,['GRUB_SELECT slot=B','HEALTHY slot=B version=1.3.16','LOGIN_ACTIVE','M11_GUI_LAUNCH action=launch','M11_GUI_EXIT action=launch','reboot: Power down'])
    need(not re.search('Kernel panic|Oops:|oom-kill:|Out of memory:|EXT4-fs error|SQUASHFS error',trace),'health')
    save(out/'result.json',dict(phase=phase,parent=parent.name,version='1.3.16',slot='B',marker=marker,disk=checkdisk(disks/(label+'.qcow2'),parent)))
    print('PASS',label)
