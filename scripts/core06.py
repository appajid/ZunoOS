from f18_slotupdate import *
prior=package
release=sea/'ZunoOS-managed-alpha-1.3.19-qemu-r1'
identity='managed-alpha-1-3-19-qemu-r1'
other=out.parent
work=scratch/task
need(release.resolve()==release and work.resolve()==work,'physical paths')
def frozen():
    p=read(good('slotfreeze','both')/'pending.json')
    need(sha(release/'release-index.json')==p['index'] and sha(release/'SHA256SUMS')==p['checksums'],'freeze')
    doc=read(release/'release-index.json')
    need(doc['candidate']==identity and doc['version']=='1.3.19' and doc['enrollment_sha256']==enrollment,'candidate')
    checks={r['path']:r['sha256'] for r in doc['artifacts']}
    need(len(checks)==len(doc['artifacts'])==8 and set(verify['MEDIA'])<=checks.keys(),'artifacts')
    checks['release-index.json']=p['index']
    need((release/'SHA256SUMS').read_text()==''.join(f'{checks[k]}  {k}\n' for k in sorted(checks)),'projection')
    inv=release/'inventory/source-inventory.json'
    need(sha(inv)==checks['inventory/source-inventory.json']==doc['source_inventory_sha256'],'inventory')
    return p,read(inv)['architectures'],checks
def verified_asset(cpu,fn,checks):
    p=release/fn(cpu)
    s=stamp(p)
    need(p.resolve()==p and not p.stat().st_mode&0o222 and sha(p)==checks[fn(cpu)] and stamp(p)==s,'media '+str(p))
    return s
