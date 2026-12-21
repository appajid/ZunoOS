import runpy,sys
from f12_common import (scripts,start,logs,disks,bulk,hd,proof,media,frozen,need,read,save,disk_check,ordered)
need(sys.argv[1].isdigit(),'attempt')
phase='update-'+sys.argv[1]
frozen(start,read(logs/'source.json')['ancestry'][str(start)])
frozen(media/'managed-alpha.raucb',proof['bundle_sha256'])
desktop=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
picker=runpy.run_path(str(scripts/'check-signed-1313-backups.py'))
def flow(ui):
    args=ui.guest.process.args
    need(args.count('-virtfs')==1 and 'readonly=on' in args[args.index('-virtfs')+1],'read-only update')
    picker['identity'](ui,'1.3.16','B')
    picker['install_from_picker'](ui,proof)
desktop['exercise']('arm64','desktop',phase,str(start.with_suffix('')),'reboot',location=(bulk,hd),workflow=flow,expected_slot='B',expected_version='1.3.16',memory_mib=1024,update_folder=media)
trace=(logs/phase/'boot.log').read_text(errors='replace')
ordered(trace,['HEALTHY slot=B version=1.3.16','ZUNO_UPDATE_UI SUBMITTED','INSTALL_WORKER_BEGIN active=B','ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1','INSTALL_WORKER_COMPLETE verified_exit=0','STAGE_COMPLETE inactive_ready=1 reboot_required=1','ZUNO_UPDATE_UI READY','reboot: Power down'])
save(logs/phase/'result.json',dict(parent=str(start),disk=disk_check(disks/(phase+'.qcow2'),start,True),signed=proof))
print('Signed A staged')
