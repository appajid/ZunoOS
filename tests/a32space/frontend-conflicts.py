from pathlib import Path
import pty,os,subprocess,termios,select,json,sys
sdk=Path(sys.argv[1]);arch=sys.argv[2];rows=[]
for suffix in ['.img.partial','.luks-header']:
 final=sdk/'tmp/a32-conflict.img';artifact=sdk/('tmp/a32-conflict'+suffix);assert not final.exists() and not artifact.exists();artifact.write_bytes(b'preserve existing artifact')
 master,slave=pty.openpty();before=termios.tcgetattr(slave);p=None
 try:
  p=subprocess.Popen(['chroot',str(sdk),'/out-a32space-r1/zuno-provision','/source.img','/tmp/a32-conflict.img',arch,'0'*64,'--create-new-image'],stdin=slave,stdout=slave,stderr=slave,start_new_session=True)
  assert p.wait(timeout=15)==2;output=b''
  while select.select([master],[],[],.05)[0]:output+=os.read(master,65536)
  assert b'Disk unlock:' not in output and b'Unfinished image or header backup exists' in output
  assert termios.tcgetattr(slave)==before and not final.exists() and artifact.read_bytes()==b'preserve existing artifact'
  rows.append({'artifact':suffix,'exit':2,'refused_before_prompt':True,'artifact_unchanged':True,'terminal_unchanged':True})
 finally:
  if p and p.poll() is None:p.kill();p.wait()
  os.close(master);os.close(slave);artifact.unlink()
Path('evidence/a3.2-space-r1',arch+'-frontend-conflicts.json').write_text(json.dumps({'result':'verified','cases':rows},indent=2)+'\n');print('A32_FRONTEND_CONFLICT_PASS',arch)
