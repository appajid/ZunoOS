from ui import *
d=W/'ui.qcow2';mode=sys.argv[1]
if mode=='install':shutil.copy(W/'pair-amd64.qcow2',d)
g=G('amd64',f'ui2-{mode}-{int(time.time())}',[(d,'qcow2',False)],extra=fs)
def click(x,y):
    ev=lambda *e:g.qmp('input-send-event',events=list(e));ab=lambda a,v,n:{'type':'abs','data':{'axis':a,'value':int(v*32767/n)}}
    ev(ab('x',x,1024),ab('y',y,768));time.sleep(1.5)
    for dn in(True,False):ev({'type':'btn','data':{'down':dn,'button':'left'}});time.sleep(.3)
try:
    g.wait('ZUNO_M9 HEALTHY',600,key=DISK);time.sleep(5);typ(g,PW);key(g,'ret');time.sleep(20);key(g,'f12');time.sleep(8);g.shot('a-system')
    if mode=='install':
        key(g,'u');time.sleep(8);click(180,561);time.sleep(6);g.shot('b-review');click(180,561);time.sleep(12);g.shot('c-after')
        try:g.wait('INSTALL_WORKER_COMPLETE',900);time.sleep(20)
        except RuntimeError as e:print('no completion',str(e)[-300:])
        g.shot('d-done');g.sh('true')
    else:
        click(75,0+17);click(405//1-320+0,718);time.sleep(6);g.shot('b-files');print(g.sh('cat /var/lib/zuno-user/note.txt; systemctl --failed --no-legend; dmesg | grep -ciE "oops|panic"; free -m | sed -n 2p')[1])
    g.off();print(g.dir)
finally:g.kill()
