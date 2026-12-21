from f18_trial import *
def lineage(child,parent):
    info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',child]))
    need(not (child.stat().st_mode&0o222) and info['virtual-size']==9332326400 and
         Path(info['full-backing-filename']).resolve()==parent.resolve(),'disk lineage')
def boot(folder,slot,version,extra=()):
    t=trace(folder/'boot.log',['GRUB_SELECT slot='+slot,'HEALTHY slot='+slot+' version='+version,'LOGIN_ACTIVE',*extra,'reboot: Power down'])
    need(re.findall('GRUB_SELECT slot=([AB])',t)==[slot] and not re.search('SQUASHFS error|oom-kill|worker query timed out|ZUNO_UPDATE_UI REFUSED|debug_shell',t),'desktop health')
    need(version+' | slot '+slot in (folder/'system.txt').read_text(),'visible identity '+slot)
    return t
hash_root=runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']
def slot_a(disk):
    return hash_root(disk,work/arch,1073741824,'A')
