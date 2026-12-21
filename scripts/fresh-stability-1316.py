"""Repeat a guided APK install on the clean, signed picker installation."""
from pathlib import Path
import os,sys,runpy
scripts=Path(__file__).resolve().parent
st=runpy.run_path(str(scripts/'stability-1316.py'))
setup,logs,disks,bulk,work,signed,read,require,sha,check,retry=(st[k] for k in
    ('setup','logs','disks','bulk','work','signed','read','require','sha','check','retry'))
gate=signed['gate']

def prepare(arch):
    source=bulk/'tester-tests'/arch/'first-B.qcow2'
    st['evidence'](work/'tester-media',st['media_pin'])
    info=read(work/'tester-media'/arch/'result.json')
    require(info['proof']==signed['check_proof'](arch) and info['root']==read(retry['logs']/arch/'roots.json')['B'],'Signed parent')
    retry['check_parent'](source,source.parent/'first.qcow2')
    signed['candidate']['source_info'](arch)
    rescue=gate['package']/'media'/arch/'managed-alpha-rescue.img'
    require(sha(rescue)==read(work/'tester-media'/(arch+'.json'))['uncompressed_sha256'],'Rescue media')
    gate['add_inputs'](arch,location=(disks,logs),source=source,apk_only=True)
    retry['check_parent'](disks/arch/'inputs.qcow2',source)
    print(arch,'signed clean parent and APK prepared',flush=True)

if __name__=='__main__':
    os.umask(0o077)
    arch=sys.argv[1]
    folder,out=setup(arch)
    for phase in sys.argv[2:]:
        if phase=='prepare':
            prepare(arch)
            continue
        resume=phase.endswith('-resume')
        phase=phase.removesuffix('-resume')
        require(phase in ('fresh1','fresh2'),'Unknown fresh test')
        if resume:
            require((folder/(phase+'.qcow2')).is_file() and not (folder/(phase+'.qcow2')).stat().st_mode & 0o222,'Saved source')
            require(not (out/(phase+'.json')).exists(),'Completed run')
        check['fresh']['run'](arch,phase,cold_only=resume,location=(disks,logs),initial_parent='inputs',candidate_profile=signed['candidate'])
        cold=st['read'](out/(phase+'.json'))['cold_label']
        for label,parent in ((phase,'inputs'),(cold,phase)):
            retry['check_parent'](folder/(label+'.qcow2'),folder/(parent+'.qcow2'))
            print(arch,label,st['inspect'](arch,label,label==phase),flush=True)
