from ui import *
d=W/'ui.qcow2';shutil.copy(W/'pair-amd64.qcow2',d)
g=G('amd64',f'ui1-{int(time.time())}',[(d,'qcow2',False)],extra=fs)
try:
    g.wait('ZUNO_M9 HEALTHY',600,key=DISK);time.sleep(5);typ(g,PW);g.shot('0-typed');key(g,'ret');time.sleep(25);g.shot('1-desktop');key(g,'f12');time.sleep(8);g.shot('2-system');key(g,'u');time.sleep(10);g.shot('3-picker');print(g.dir)
finally:g.kill()
