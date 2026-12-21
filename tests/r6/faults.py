import sys;from lab import *;import dbgcfg;sys.path.insert(0,str(W/'src/scripts/r6'));import build_template as T
a=sys.argv[1];only=sys.argv[2:];M=1<<20;out=W/f'faults-{a}.json';R=json.loads(out.read_text()) if out.exists() else {}
fs=['-fsdev',f'local,id=u,path={W}/inbox-{a},security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=u,mount_tag=zuno-updates']
NOTE='/var/lib/zuno-user/note.txt'
def start(d,n,**k):
    global g
    for x in (W/'runs').glob(f'{n}-{a}'):x.rename(W/'old'/f'{x.name}-{int(time.time())}')
    g=G(a,f'{n}-{a}',[(d,'qcow2',False)],extra=fs,**k);return g
def healthy(slot,ver,t=600):
    g.wait(f'ZUNO_ROOT VERIFIED slot={slot} version={ver}',t);g.wait(f'ZUNO_M9 HEALTHY slot={slot} version={ver}',t,key=DISK,fail=('Kernel panic',))
def note():
    rc,o=g.sh(f'cat {NOTE}');assert 'kept' in o,o
def env():
    return dict(re.findall(r'(\w+)=([\w ]+?)(?: \||$)',g.sh('grub-editenv /boot-state/grub/grubenv list | tr "\\n" "|" | sed "s/|/ |/g"')[1].strip()))
def stage(v,t=900):
    o=g.sh(f'systemctl start state-inbox.mount; /usr/lib/zunoos/zuno-update stage {v}.raucb; echo ST=$?',t)[1]
    for _ in range(120):
        o=g.sh('/usr/lib/zunoos/zuno-update stage-status; echo SS=$?',60)[1]
        if 'SS=75' not in o:break
        time.sleep(5)
    return o
def boot_edit(d,fn):
    raw=W/f'be-{a}.raw';dbgcfg.get(d,130*M,64*M,raw);m=W/f'be-{a}';m.mkdir(exist_ok=True);subprocess.run(['mount','-o','loop',raw,m],check=True)
    try:fn(m)
    finally:subprocess.run(['umount',m],check=True)
    dbgcfg.put(d,raw,130*M)
def poke(d,off,n=1):
    f=W/f'pk-{a}';dbgcfg.get(d,off//M*M,M,f);b=bytearray(f.read_bytes());i=off%M
    for k in range(n):b[i+k]^=1
    f.write_bytes(b);dbgcfg.put(d,f,off//M*M)
def prep():
    st,pr=W/f'staged-{a}.qcow2',W/f'pair-{a}.qcow2'
    if pr.exists():return st,pr
    d=W/f'prep-{a}.qcow2'
    if not st.exists():
     child(W/f'base-{a}.qcow2',d);dbgcfg.debug(d);start(d,'prep');healthy('A','1.3.20')
     g.sh(f'echo kept > {NOTE}; chown 996:988 {NOTE}; sync');assert 'STAGE_COMPLETE' in stage('1.3.21');g.off();shutil.copy(d,st)
    shutil.copy(st,d);start(d,'prep2');healthy('B','1.3.21');g.off();shutil.copy(d,pr);return st,pr
st,pr=prep()
def rec(m,s):return m/f'slots/{s}.rec'
def cms(v,arch=a,key='good'):
    b=T.signature(W/f'rel/{arch}/{v}.raucb')
    if key=='good':return b
    t=subprocess.run(['openssl','cms','-verify','-inform','DER','-noverify','-binary'],input=b,capture_output=True).stdout
    return subprocess.run(['openssl','cms','-sign','-binary','-nodetach','-outform','DER','-md','sha256','-signer',W/f'keys/{key}/leaf.pem','-inkey',W/f'keys/{key}/leaf.key'],input=t,capture_output=True,check=True).stdout
other='arm64' if a=='amd64' else 'amd64'
def flip(m):
    p=rec(m,'B');b=bytearray(p.read_bytes());b[700]^=4;p.write_bytes(b)
def cut_file(m):
    with rec(m,'B').open('r+b') as f:f.truncate(4096)
damage={ # name: (edit, reason)
 'payload-first-block':(lambda d:poke(d,1218*M+8192),'payload-digest'),
 'payload-last-block':(lambda d:poke(d,1218*M+(W/f'rel/{a}/1.3.21.sqfs').stat().st_size-1),'payload-digest'),
 'record-bit':(lambda d:boot_edit(d,flip),'record-checksum'),
 'record-truncated':(lambda d:boot_edit(d,cut_file),'record-file'),
 'record-empty':(lambda d:boot_edit(d,lambda m:rec(m,'B').write_bytes(bytes(65536))),'record-empty-or-unknown'),
 'record-deleted':(lambda d:boot_edit(d,lambda m:rec(m,'B').unlink()),'record-missing'),
 'record-of-other-slot':(lambda d:boot_edit(d,lambda m:rec(m,'B').write_bytes(rec(m,'A').read_bytes())),'payload-digest'),
 'record-other-architecture':(lambda d:boot_edit(d,lambda m:rec(m,'B').write_bytes(T.seal(cms('1.3.21',other)))),'architecture-or-channel'),
 'record-other-signer':(lambda d:boot_edit(d,lambda m:rec(m,'B').write_bytes(T.seal(cms('1.3.21',key='other')))),'record-signature')}
tests={}
def case(f):tests[f.__name__.replace('_','-')]=f;return f
for n,(edit,why) in damage.items():
    def f(n=n,edit=edit,why=why):
        d=child(st,W/f'f-{n}-{a}.qcow2');edit(d);start(d,n)
        g.wait('GRUB_SELECT slot=B',200);g.wait(f'REFUSED reason={why}',300,fail=('VERIFIED slot=B',));g.wait('BLOCKED before_mount=1');assert b'Enter passphrase' not in g.raw()
        g.wait('GRUB_SELECT slot=A',200);healthy('A','1.3.20');note();return 'refused before unlock, A recovered, file kept'
    tests[n]=f
@case
def both_records_damaged():
    def e(m):
        for s in 'AB':rec(m,s).write_bytes(b'\xff'*65536)
    d=child(st,W/f'f-both-{a}.qcow2');boot_edit(d,e);start(d,'both');g.wait('REFUSED',300);g.wait('REFUSED',300);g.wait('NO_BOOTABLE_SLOT',200);assert b'Enter passphrase' not in g.raw();return 'neither slot started'
@case
def other_slot_destroyed():
    d=child(pr,W/f'f-dead-{a}.qcow2');z=W/f'z-{a}';z.write_bytes(b'\xa5'*(200*M));dbgcfg.put(d,z,194*M);start(d,'dead');healthy('B','1.3.21');note();return 'B runs with A destroyed'
@case
def candidate_fails_health():
    def e(m):
        c=m/'grub/grub.cfg';s=c.read_text();c.write_text(s.replace('set rootpart=5','set rootpart=5\n  set bad=systemd.mask=zuno-session.service').replace('panic=3','panic=3 $bad'))
    d=child(st,W/f'f-health-{a}.qcow2');boot_edit(d,e);start(d,'health');g.wait('VERIFIED slot=B',300);g.wait('HEALTH_FAILED slot=B',600,key=DISK);g.wait('GRUB_SELECT slot=A',300);healthy('A','1.3.20');note();return 'automatic return to A, file kept'
@case
def clock_1970():
    d=child(pr,W/f'f-1970-{a}.qcow2');start(d,'1970',rtc='1970-01-02T00:00:00');healthy('B','1.3.21');g.sh('systemctl stop systemd-timesyncd; date -s 1970-01-02');o=stage('1.3.22');e=env();assert 'TRUST_REFUSED' in g.raw().decode(errors='replace') and 'STAGE_COMPLETE' not in o,o;assert e['A_OK']=='1' and e['ORDER']=='B A',e;return 'boots, update refused, both slots kept'
@case
def certificate_expired():
    d=child(pr,W/f'f-2031-{a}.qcow2');start(d,'2031',rtc='2031-06-01T00:00:00');healthy('B','1.3.21');o=stage('1.3.22');e=env();assert 'TRUST_REFUSED' in g.raw().decode(errors='replace') and 'STAGE_COMPLETE' not in o,o;assert e['A_OK']=='1' and e['ORDER']=='B A',e;return 'boots, update refused, both slots kept'
@case
def wrong_signer_update():
    p=W/f'inbox-{a}/foreign.raucb'
    if not p.exists():subprocess.run(['rauc','bundle','--cert',W/'keys/other/leaf.pem','--key',W/'keys/other/leaf.key',W/f'rel/{a}/c-1.3.22',p],check=True,capture_output=True)
    d=child(pr,W/f'f-foreign-{a}.qcow2');start(d,'foreign');healthy('B','1.3.21');o=stage('foreign');e=env();assert 'TRUST_REFUSED' in g.raw().decode(errors='replace') and 'STAGE_COMPLETE' not in o,o;assert e['A_OK']=='1',e;assert 'SLOT_VERIFIED slot=A version=1.3.20' in g.sh('/usr/lib/zunoos/zuno-bootcheck verify-slot A')[1];return 'refused, A still verified'
@case
def disk_full_then_retry():
    d=child(pr,W/f'f-full-{a}.qcow2');start(d,'full');healthy('B','1.3.21');g.sh('n=$(df -B1 --output=avail /state | tail -1); fallocate -l $((n-100000000)) /state/fill; df -m /state');o=stage('1.3.22');e=env();assert 'STAGE_COMPLETE' not in o and e['A_OK']=='1' and e['ORDER']=='B A',(o,e)
    g.sh('rm /state/fill; sync');o=stage('1.3.22');assert 'STAGE_COMPLETE' in o,o;assert env()['ORDER']=='A B';return 'refused with both slots kept, retry worked after freeing space'
def cut(mark,delay,slot,ver,retry=False):
    def f():
        n='cut-'+mark.lower().replace('_','-')+(f'-{delay}' if delay else '')
        d=child(pr,W/f'f-{n}-{a}.qcow2');start(d,n);healthy('B','1.3.21')
        g.so_send=g.sh('systemctl start state-inbox.mount; (/usr/lib/zunoos/zuno-update stage 1.3.22.raucb >/dev/null 2>&1 &)')
        g.wait(f'{mark} slot=A',600);time.sleep(delay);g.kill()
        start(d,n+'-boot');healthy(slot,ver);note()
        if slot=='B':
            e=env();assert e['A_OK']=='0',e
            if retry:
                o=stage('1.3.22');assert 'STAGE_COMPLETE' in o,o;g.off();start(d,n+'-retry');healthy('A','1.3.22');note()
        return f'{slot} {ver} starts, file kept'+(', retry installs' if retry else '')
    return f
tests['cut-after-disable']=cut('TARGET_DISABLED',0,'B','1.3.21')
tests['cut-after-record']=cut('ZUNO_M9 RECORD_WRITTEN',0,'B','1.3.21')
tests['cut-during-payload']=cut('ZUNO_M9 RECORD_WRITTEN',12,'B','1.3.21',True)
tests['cut-after-payload']=cut('PAYLOAD_WRITTEN',0,'B','1.3.21')
tests['cut-after-verify']=cut('PAYLOAD_VERIFIED',0,'B','1.3.21')
tests['cut-after-activate']=cut('TARGET_ACTIVE',0,'A','1.3.22')
for n,f in tests.items():
    if (only and n not in only) or R.get(n,{}).get('pass'):continue
    for x in (W/'runs').glob(f'{n}*-{a}'):x.rename(W/'old'/f'{x.name}-{int(time.time())}')
    t=time.time();g=None
    try:R[n]={'pass':True,'result':f()}
    except BaseException as e:
        R[n]={'pass':False,'result':repr(e)[-1500:]}
        if isinstance(e,KeyboardInterrupt):raise
    finally:
        if g:g.kill()
    R[n]['s']=round(time.time()-t);print('PASS' if R[n]['pass'] else 'FAIL',n,R[n]['s'],R[n]['result'][-700:],flush=True);out.write_text(json.dumps(R,indent=1))
print('DONE',sum(r['pass'] for r in R.values()),'/',len(tests))
