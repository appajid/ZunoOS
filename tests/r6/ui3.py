from ui import *;import dbgcfg
a=sys.argv[1];d=W/f'ui3-{a}.qcow2';shutil.copy(W/f'pair-{a}.qcow2',d);shots=[]
fs1=['-fsdev',f'local,id=u,path={W}/inbox-{a},security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=u,mount_tag=zuno-updates']
fs2=['-fsdev',f'local,id=u,path={W}/inbox-{a}-ui,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=u,mount_tag=zuno-updates']
def click(g,x,y):
    ev=lambda *e:g.qmp('input-send-event',events=list(e));ab=lambda ax,v,n:{'type':'abs','data':{'axis':ax,'value':int(v*32767/n)}}
    ev(ab('x',x,1024),ab('y',y,768));time.sleep(1.5)
    for dn in(True,False):ev({'type':'btn','data':{'down':dn,'button':'left'}});time.sleep(.3)
def login(g,slot,ver):
    g.wait(f'ZUNO_ROOT VERIFIED slot={slot} version={ver}',600);g.wait(f'ZUNO_M9 HEALTHY slot={slot} version={ver}',900,key=DISK);time.sleep(8);typ(g,PW);key(g,'ret');time.sleep(25)
g=G(a,f'ui3-{a}-1',[(d,'qcow2',False)],extra=fs1)
try:
    g.wait('ZUNO_M9 HEALTHY slot=B version=1.3.21',900,key=DISK)
    o=g.sh('systemctl start state-inbox.mount; /usr/lib/zunoos/zuno-update stage 1.3.25.raucb; while :; do s=$(/usr/lib/zunoos/zuno-update stage-status 2>&1); [ $? = 75 ] || break; sleep 5; done; echo "$s"',1800)[1];assert 'STAGE_COMPLETE' in o,o[-800:];g.off()
    g=G(a,f'ui3-{a}-2',[(d,'qcow2',False)],extra=fs2);login(g,'A','1.3.25');key(g,'f12');time.sleep(8);shots.append(g.shot('1-system'))
    key(g,'u');time.sleep(8);click(g,180,561);time.sleep(6);click(g,180,561);t=time.time()
    for i in range(60):
        time.sleep(20);b=g.raw()
        if i in(0,2):shots.append(g.shot(f'2-progress-{i}'))
        if b'ZUNO_UPDATE_UI READY' in b:break
    time.sleep(5);shots.append(g.shot('3-ready'));print('ready after',round(time.time()-t),'s','READY' if b'ZUNO_UPDATE_UI READY' in g.raw() else 'NOT READY','checks',g.raw().count(b'ZUNO_UPDATE_UI WORKING'))
    g.off()
    g=G(a,f'ui3-{a}-3',[(d,'qcow2',False)],extra=fs2);login(g,'B','1.3.26');key(g,'f12');time.sleep(8);shots.append(g.shot('4-after'));print(g.sh('cat /var/lib/zuno-user/note.txt')[1][-40:]);g.off()
finally:
    g.kill()
    from PIL import Image;o=Image.new('RGB',(2048,768*((len(shots)+1)//2)))
    for i,p in enumerate(shots):o.paste(Image.open(p).convert('RGB'),((i%2)*1024,(i//2)*768))
    o.save(W/f'ui3-{a}.png')
