"""Check each Notepad pane separately and test returning from detail after first save."""
from pathlib import Path
import os,runpy,time,sys
scripts=Path(__file__).resolve().parent
st=runpy.run_path(str(scripts/'stability-1316.py'))
gate=st['signed']['gate']
visible=gate['retention']['visible']
qa=gate['qa']
row=(16,121,335,187)
pane=(345,120,997,235)

def has(path,note,box):
    try:
        visible(path,note,box)
        return True
    except ValueError:
        return False

def check_opened(out,note):
    visible(out/'note-list.png',note,row)
    visible(out/'opened.png',note,pane)

def exercise(arch,label):
    folder,out=st['setup'](arch)
    note=st['read'](st['retry']['logs']/arch/'note-records.json')['cold']['note']
    def test(ui):
        time.sleep(1)
        gate['apps'](ui)
        qa['launcher_icon'](ui,True,False,'before-install')
        ui.click(353,719)
        time.sleep(1)
        gate['compatibility'](ui,arch,'notepad','seed')
        time.sleep(5)
        text=ui.snap('after-save').lower()
        snap=ui.out/'after-save.png'
        listed=has(snap,note,row)
        shown=has(snap,note,pane)
        st['require'](listed or shown,'Note neither visible nor listed')
        if not listed and shown:
            ui.click(45,92)
        qa['observe'](ui,'list',lambda t:has(ui.out/'list.png',note,row),timeout=35)
        ui.click(129,150)
        qa['observe'](ui,'selected',lambda t:has(ui.out/'selected.png',note,pane),timeout=35)
        st['write'](ui.out/'panes.json',dict(initial_list=listed,initial_detail=shown,
            initial_empty_message='no notes found' in text,back_used=not listed,
            list_checked=True,selected_text=note))
    st['signed']['desktop']['exercise'](arch,'notepad',label,'inputs','reboot',
        location=(st['disks'],st['logs']),expected_slot='B',expected_version='1.3.16',
        workflow=test,screenshot_dir=folder)
    st['retry']['check_parent'](folder/(label+'.qcow2'),folder/'inputs.qcow2')
    print(st['inspect'](arch,label,True))

if __name__=='__main__':
    os.umask(0o077)
    exercise('arm64','list-check-2')
