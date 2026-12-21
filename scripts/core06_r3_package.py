"""Private R3 package. The inherited ip and cp authenticate R2 only."""
from core06_r3_public import *
r3=sea/'ZunoOS-managed-alpha-1.3.19-qemu-r3'
cid='managed-alpha-1-3-19-qemu-r3'
handoff=other/'Rescue-1.3.19-R3'
need(r3.resolve()==r3 and handoff.resolve()==handoff and handoff.is_dir(),'release paths')
def package_receipt(**kw):
    write(out/'verified.json',dict(candidate=cid,release=False,physical_arm64='pending',cms='pending',**kw))
def frozen_r3():
    folder=good('slotr3freeze','both')
    p=read(folder/'verified.json')
    need(p['candidate']==cid and p['arch']=='both' and p['cms']=='pending' and
         sha(r3/'release-index.json')==p['index'] and sha(r3/'SHA256SUMS')==p['checksums'],'R3 receipts')
    for k,s in p['stamps'].items():
        need(stable(r3/k)==s,'frozen '+k)
    return folder,p
