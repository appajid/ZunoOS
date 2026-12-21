"""Reboot the last x86 trial and audit all three independent installations."""
import json,os,runpy,sys
from pathlib import Path
scripts=Path(__file__).resolve().parent
load=runpy.run_path(str(scripts/'kernel-load-1316.py'))
st,arch,folder,out,bulk,logs,base,signed,note,require,read,write=(load[k] for k in
    ('st','arch','folder','out','bulk','logs','base','signed','note','require','read','write'))
retry=st['retry']
ui=runpy.run_path(str(scripts/'verify-1316-note-list.py'))

def reboot(labels):
    parent=labels[-1]
    signed['desktop']['exercise'](arch,'notepad','cold',parent,'reboot',location=(bulk,logs),
        expected_slot='B',expected_version='1.3.16',workflow=signed['app_workflow'](note),screenshot_dir=folder)
    retry['check_parent'](folder/'cold.qcow2',folder/(parent+'.qcow2'))
    ui['check_opened'](out/'cold',note)
    log=out/'cold/boot.log'
    require('debug-shell.service' not in log.read_text(errors='replace'),'QA console remains')
    print('Ordinary cold boot',st['check']['fresh']['check_boot'](log,arch,False,'1.3.16'),flush=True)

def targets(labels):
    require(len(labels)==len(set(labels))==3 and all(s in ('load1','load2','load3','load4','load5','load6') for s in labels),'Trials')
    points={}
    for label in labels:
        disk=folder/(label+'.qcow2')
        retry['check_parent'](disk,base)
        require('SOAK_COMPLETE' in (out/label/'boot.log').read_text(errors='replace'),'Incomplete soak')
        points[label]=disk
    return points

def hash_slots(points):
    size=signed['config'](st['work']/arch/'update-manifest.raucm').getint('image.rootfs','size')
    expect=read(retry['logs']/arch/'roots.json')['B']
    for label,disk in points.items():
        root=signed['hash_root'](disk,folder,size,'B')
        require(root==expect,'Signed root '+label)
        path=out/label/'root.json'
        if path.exists():
            require(read(path)==root,'Prior hash')
        else:
            write(path,root)
        print(label,'slot B readback passed',flush=True)

def check_records(records):
    require(list(records)==['seed','second','third','cold'],'Database snapshot count')
    for r in records.values():
        rows=dict(r['records'])
        require(r['note']==note and rows['NoteContents']==[1,note,None] and
                rows['NoteMetadata'][:2]==[1,note] and len(r['records'])==2,'Note content')
    require(records['third']==records['cold'],'Cold metadata continuity')

def audit(labels,points):
    rescue=signed['gate']['package']/'media'/arch/'managed-alpha-rescue.img'
    require(st['sha'](rescue)==read(retry['recovery']/arch/'source.json')['rescue_sha256'],'Signed rescue')
    sources=dict(zip(('seed','second','third','cold'),points.values(),strict=True))
    records=retry['rollback']['audit']['read_checkpoints'](arch,'notepad',out,folder,sources)
    check_records(records)
    write(out/'audit.json',dict(order=list(points),records=records))
    print('Four SQLite checks passed. Exact third to cold match.',flush=True)

if __name__=='__main__':
    os.umask(0o077)
    action=sys.argv[1]
    labels=sys.argv[2:]
    load['setup']()
    points=targets(labels)
    if action in ('reboot','all'):
        reboot(labels)
    points['cold']=folder/'cold.qcow2'
    retry['check_parent'](points['cold'],points[labels[-1]])
    if action in ('audit','all'):
        audit(labels,points)
    if action in ('hash','all'):
        hash_slots(points)
