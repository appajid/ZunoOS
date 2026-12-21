"""Private R4 package. The R3 signed index anchors the unchanged updates."""
from core06_r4_public import *
r4=sea/'ZunoOS-managed-alpha-1.3.19-qemu-r4'
cid='managed-alpha-1-3-19-qemu-r4'
handoff=other/'Rescue-1.3.19-R4'
need(r4.resolve()==r4 and handoff.resolve()==handoff and handoff.is_dir(),'release paths')
def package_receipt(**kw):
    write(out/'verified.json',dict(candidate=cid,request=request_id,parent_index=ipin,parent_cms=cpin,release=False,physical_arm64='pending',cms='pending',**kw))
def frozen_r4():
    folder=good('slotr4freeze','both')
    p=read(folder/'verified.json')
    need(p['candidate']==cid and p['arch']=='both' and p['cms']=='pending' and
         sha(r4/'release-index.json')==p['index'] and sha(r4/'SHA256SUMS')==p['checksums'],'R4 receipts')
    need(p['request']==request_id and p['parent_index']==ipin and p['parent_cms']==cpin,'source pins')
    paths={str(f.relative_to(r4)) for f in r4.rglob('*') if not f.is_dir() or f.is_symlink()}
    need(paths==set(p['stamps']) and len(paths)==10,'closed package file list')
    for k,s in p['stamps'].items():
        need(stable(r4/k)==s,'frozen '+k)
    return folder,p
