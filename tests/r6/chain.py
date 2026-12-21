# 1.3.20 A -> 1.3.21 B -> 1.3.22 A -> 1.3.23 B on one disk, then operator rollback to A.
import sys;from lab import *;import dbgcfg
a=sys.argv[1];d=child(W/f'base-{a}.qcow2',W/f'chain-{a}.qcow2');dbgcfg.debug(d);res=[]
fs=['-fsdev',f'local,id=u,path={W}/inbox-{a},security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=u,mount_tag=zuno-updates']
(W/f'inbox-{a}').mkdir(exist_ok=True)
for v in ('1.3.21','1.3.22','1.3.23'):
    p=W/f'inbox-{a}/{v}.raucb'
    if not p.exists():os.link(W/f'rel/{a}/{v}.raucb',p)
def boot(n,slot,ver):
    global g
    g=G(a,f'chain-{a}-{n}',[(d,'qcow2',False)],extra=fs)
    g.wait(f'ZUNO_ROOT VERIFIED slot={slot} version={ver}',420,fail=('REFUSED','BLOCKED'))
    g.wait(f'ZUNO_M9 HEALTHY slot={slot} version={ver}',600,key=DISK,fail=('HEALTH_FAILED','Kernel panic'))
    res.append((n,slot,ver,'healthy',round(time.time()-g.t0)));print(res[-1],flush=True)
    return g
def update(g,ver,target):
    t=time.time();rc,o=g.sh(f'systemctl start state-inbox.mount && /usr/lib/zunoos/zuno-update stage {ver}.raucb; while :; do s=$(/usr/lib/zunoos/zuno-update stage-status 2>&1); r=$?; [ $r = 75 ] || break; sleep 5; done; echo "$s"; grub-editenv /boot-state/grub/grubenv list | tr "\\n" " "',1800)
    b=g.raw().decode(errors='replace');steps=re.findall(r'(TARGET_DISABLED|RECORD_WRITTEN|PAYLOAD_WRITTEN|PAYLOAD_VERIFIED|TARGET_ACTIVE) slot='+target,b);print(ver,steps,round(time.time()-t),'s',flush=True)
    assert 'STAGE_COMPLETE inactive_ready=1' in o,o[-3000:]
    assert list(dict.fromkeys(steps))==['TARGET_DISABLED','RECORD_WRITTEN','PAYLOAD_WRITTEN','PAYLOAD_VERIFIED','TARGET_ACTIVE'],steps
    print(re.findall(r'ORDER.*',o)[-1])
try:
    g=boot(1,'A','1.3.20');print(g.sh('echo kept-by-every-update > /var/lib/zuno-user/note.txt; chown 996:988 /var/lib/zuno-user/note.txt; sync; sha256sum /var/lib/zuno-user/note.txt')[1][-120:])
    update(g,'1.3.21','B');g.off()
    g=boot(2,'B','1.3.21');update(g,'1.3.22','A');g.off()
    g=boot(3,'A','1.3.22');update(g,'1.3.23','B');g.off()
    g=boot(4,'B','1.3.23');rc,o=g.sh('cat /var/lib/zuno-user/note.txt; rauc status mark-active other; grub-editenv /boot-state/grub/grubenv list | tr "\\n" " "');print(o[-300:]);assert 'kept-by-every-update' in o;g.off()
    g=boot(5,'A','1.3.22');rc,o=g.sh('cat /var/lib/zuno-user/note.txt');assert 'kept-by-every-update' in o;g.off()
    print('CHAIN PASS',a,res)
except BaseException as e:
    print('FAIL',repr(e)[:4000]);print(g.tail(2500));g.kill();raise SystemExit(1)
