from core06 import *
from f18_vm import strict_fsck
salvage=runpy.run_path(str(scripts/'check-1312-r2-file-salvage.py'))
notes=salvage['notes']
native=salvage['native']
chord=salvage['chord']
exercise=runpy.run_path(str(scripts/'fresh-apps-ui.py'))['exercise']
def files_boot(parent,label,slot,version,create=False,*,recover=False):
    def workflow(ui):
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
        need('version='+version+' slot='+slot in ui.guest.wait('\n').decode() and version in ui.snap('system'),'visible OS')
        ui.q.key('esc')
        time.sleep(.6)
        native['show_files'](ui)
        if create:
            for filename,text in notes.items():
                chord(ui.q,'ctrl','n')
                ui.type_text(filename)
                ui.q.key('tab')
                ui.type_text(text)
                ui.event('FILE_ACTION kind=5 ok=1',lambda:chord(ui.q,'ctrl','s'))
            ui.q.key('esc')
            ui.q.key('esc')  # Direct page assignment. exercise checks Home focus before shutdown.
        else:
            for filename,text in notes.items():
                chord(ui.q,'ctrl','f')
                ui.q.key('esc')
                chord(ui.q,'ctrl','f')
                ui.event(f'SEARCH bytes={len(filename)} matches=1',lambda:ui.type_text(filename))
                ui.q.key('ret')
                ui.event(f'DOCUMENT_OPEN bytes={len(text)}',lambda:ui.q.key('ret'))
                native['check_preview'](ui,text,filename[:-4])
            ui.q.key('esc')
            ui.q.key('esc')
    exercise(arch,'desktop',label,str(parent.with_suffix('')),'reboot',location=(work,out),expected_slot=slot,
             expected_version=version,workflow=workflow,memory_mib=2048,control_root=work,screenshot_dir=out/arch/label,
             recovery_unlock=recover,verify_login_refusal=recover)
    disk=work/arch/(label+'.qcow2')
    lineage(disk,parent)
    t=boot(out/arch/label,slot,version,['FILE_ACTION kind=5 ok=1']*2 if create else ['DOCUMENT_OPEN bytes='+str(len(v)) for v in notes.values()])
    print(arch,label,slot,version,'Files saved both notes' if create else 'both previews match')
    return disk
def seed_parent():
    clean=good('slotblank',arch)
    ev=read(clean/'verified.json')
    disk=scratch/clean.name/arch/'seed.qcow2'
    need(stamp(disk)==ev['seed'] and ev['index']==frozen()[0]['index'],'frozen seed')
    return disk
