"""Validate real negative boots on guarded children. The rebuilt parents stay read-only."""
from core06_r2 import *
from f18_vm import assemble
b=result('make')
boot=result('boot')
baseimg=Path(b['file'])
need(stamp(baseimg)==b['stamp'] and boot['rescue']==b['sha256'] and not baseimg.stat().st_mode&0o222,'parent')
folder=scratch/task
folder.mkdir()
modes=['damaged','missing','incomplete','status8','status4']
targets=[]
for mode in modes:
    path=folder/(mode+'.qcow2')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','raw','-b',baseimg,path],check=True)
    targets.append((path,'qcow2','child-'+mode))
cmd=(scripts/'f18_faults.sh').read_text().replace('@INIT@',b['initrd']).replace('@GUARD@',b['guard'])
build=assemble(cmd,targets,out/'children.log')
need('FAULT_COPIES_READY' in build and 'Free inodes count wrong' in build,'negative controls')
expected={'damaged':'warning status=0' if 'DAMAGE_EXIT=0' in build else 'checker status=4',
          'missing':'checker-unavailable status=127','incomplete':'incomplete status=1',
          'status8':'checker status=8','status4':'checker status=4'}
support=runpy.run_path(str(scripts/'storage-profile-rescue.py'))
for mode,(path,fmt,serial) in zip(modes,targets):
    log=out/(mode+'.log')
    path.chmod(0o400)
    subprocess.run(['qemu-img','check','-q',path],check=True)
    pre=sha(path)
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        g=support['Guest'](arch,path,log,Path(temp),[],readonly=True,image_format=fmt,prioritize_os_disk=True)
        try:
            g.wait('ZUNO_RESCUE_FS REFUSED',timeout=125)
            need(g.process.wait(timeout=45)==0,'refusal did not power down')
        finally:g.close()
    t=log.read_text(errors='replace').replace('\r','')
    need('ZunoOS independent rescue' in t and t.count('ZUNO_RESCUE_FS REFUSED')==1 and
         'ZUNO_RESCUE_FS REFUSED reason='+expected[mode] in t and
         t.index('ZUNO_RESCUE_FS REFUSED')<t.index('Rescue disk check incomplete')<t.index('reboot: Power down'),'refusal '+mode)
    need(not re.search('ZUNO_RESCUE#|ZUNO_RESCUE_READY|ZUNO_RESCUE_FS VERIFIED|Running /scripts/local-bottom|Kernel panic|File system check failed|offline installation / rescue console',t),'boot went too far')
    if mode=='damaged':need('Free inodes count wrong' in t and 'Fix? no' in t,'real inconsistency')
    if mode=='incomplete':need('Pass 1:' in t and 'Pass 2:' not in t,'truncation')
    if mode.startswith('status'):need('FAULT_INJECTED_'+mode in t,'fault not executed')
    need(sha(path)==pre and stamp(baseimg)==b['stamp'],'changed during test')
    write(out/(mode+'.json'),dict(arch=arch,test_only=True,parent=b['sha256'],overlay=pre,trace=sha(log),observed=expected[mode],console=False,poweroff=True))
    print(arch,mode,'refused correctly')

write(out/'verified.json',dict(arch=arch,rescue=b['sha256'],refused=expected,overlays_only=True))
