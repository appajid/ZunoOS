from pathlib import Path
import os,pty,subprocess,termios,select,time,json,sys,signal
sdk=Path(sys.argv[1]);arch=sys.argv[2];rows=[]
for label,payload in [('overflow',b'x'*129+b'\n'),('short',b'bad\n'),('nonprintable',b'a'*20+b'\xff\n'),('signal',None)]:
 master,slave=pty.openpty();before=termios.tcgetattr(slave);assert before[3]&termios.ECHO
 p=subprocess.Popen(['chroot',str(sdk),'/out-a32space-r1/zuno-provision','/source.img','/tmp/a24-never-created.img',arch,'0'*64,'--create-new-image'],stdin=slave,stdout=slave,stderr=slave,start_new_session=True)
 out=b'';end=time.monotonic()+20
 try:
  while b'Disk unlock: ' not in out:
   assert p.poll() is None and time.monotonic()<end
   if select.select([master],[],[],.1)[0]:out+=os.read(master,65536)
  assert not termios.tcgetattr(slave)[3]&termios.ECHO
  limits=Path('/proc',str(p.pid),'limits').read_text();line=next(v for v in limits.splitlines() if v.startswith('Max core file size'));assert line.split()[4:6]==['0','0']
  if payload is None:p.send_signal(signal.SIGTERM)
  else:os.write(master,payload)
  assert p.wait(timeout=15)==3
  assert termios.tcgetattr(slave)[3]&termios.ECHO,'terminal echo was not restored'
  while select.select([master],[],[],.05)[0]:out+=os.read(master,65536)
  if payload:assert payload.strip() not in out
  assert not (sdk/'tmp/a24-never-created.img').exists()
  rows.append({'case':label,'exit':3,'echo_restored':True,'no_destination':True,'no_echo':True,'core_limit_zero':True})
 finally:
  if p.poll() is None:p.kill();p.wait()
  os.close(master);os.close(slave)
Path('evidence/a3.2-space-r1',arch+'-frontend-pty-core.json').write_text(json.dumps({'result':'verified','cases':rows},indent=2)+'\n');print('A32_FRONTEND_PTY_PASS',arch)
