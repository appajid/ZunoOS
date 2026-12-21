# Keep one desktop VM running and take commands from a folder: cmd-N.py files run inside this process.
import sys,traceback;from ui import *
a=sys.argv[1];disk=Path(sys.argv[2]);extra=sys.argv[3:]
g=G(a,f'drive-{a}-{int(time.time())}',[(disk,'qcow2',False)],extra=[x for x in extra])
box=W/f'box-{a}';box.mkdir(exist_ok=True)
def click(x,y,btn='left',n=1):
    ev=lambda *e:g.qmp('input-send-event',events=list(e));ab=lambda ax,v,m:{'type':'abs','data':{'axis':ax,'value':int(v*32767/m)}}
    ev(ab('x',x,1024),ab('y',y,768));time.sleep(1)
    for _ in range(n):
        for dn in(True,False):ev({'type':'btn','data':{'down':dn,'button':btn}});time.sleep(.15)
def shot(n):return g.shot(n)
k=0
while g.p.poll() is None:
    f=box/f'cmd-{k}.py'
    if f.exists():
        try:exec(f.read_text());r='OK'
        except Exception:r=traceback.format_exc()
        (box/f'out-{k}.txt').write_text(r);k+=1
    time.sleep(.5)
