"""Keep the R4 pre-signing chain separate from the R3 signed parent and lab runs."""
from core06_guard import *
need(task.startswith(('slotr4','slotr5')),'R4 lineage')
audit4='0d8ce73db8cd24f4c2ac59ae34239a8540eb8c710603ef967d9b80eaecf1bc58'
validated=good('slotr3guardreview','both')/'audit.json'
need(sha(validated)==audit4,'guard evidence')
lab=read(validated)
need((lab['source_index'],lab['source_cms'],lab['policy'])==(ipin,cpin,sha(policy)),'reviewed guard')
refs=read(inv)['architectures']
def finish(**kw):
    need(frozen_r3()==(frozen,pins) and authenticate_r3()==(sig,cpin),'signed originals')
    if arch in arches:
        need(reference(arch)==(source,ref),'unchanged seed')
        kw.update(reference=ref)
    write(out/'verified.json',dict(arch=arch,source_index=ipin,source_cms=cpin,candidate='1.3.19 R4',
         policy=sha(policy),review=audit4,release=False,signatures_pending=True,physical_arm64='pending',**kw))
def r4_job(stage,cpu):
    d=good('slotr4'+stage,cpu)
    v=read(d/'verified.json')
    need(v['source_index']==ipin and v['source_cms']==cpin and v['arch']==cpu and v['policy']==sha(policy)
         and v['candidate']=='1.3.19 R4' and v['signatures_pending'] and not v['release']
         and v['review']==audit4 and v['reference']==reference(cpu)[1],'R4 receipt')
    return d,v
def boot_parent():
    d,v=r4_job('make',arch)
    p=scratch/d.name/arch/'trial.qcow2'
    need(stable(p)==v['trial'] and stable(Path(v['file']))==v['stamp'] and sha(d/'assembly.log')==v['assembly'],'R4 test image')
    lineage(p,source)
    return p
