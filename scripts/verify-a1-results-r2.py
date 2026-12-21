"""Independent host-side audit of four stopped ordinary workflow records."""
from pathlib import Path
import json,hashlib,subprocess,sys,re
ROOT=Path(__file__).resolve().parents[1];E=ROOT/'evidence/a1-r2'
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 cases={}
 deriv=json.loads((E/'controller-derivation.json').read_text())
 source=(ROOT/deriv['source']).read_text();derived=(ROOT/deriv['derived']).read_text()
 assert digest(ROOT/deriv['source'])==deriv['source_sha256'] and digest(ROOT/deriv['derived'])==deriv['derived_sha256']
 expected=source.replace("E=Path('evidence/m15.2-r1');D=Path(f'build/m152-r1-{arch}').resolve()", "E=Path('evidence/a1-r2');D=Path(f'build/a1-r2-{arch}').resolve()")
 expected=expected.replace("wait('role=launcher width=1024 height=768');time.sleep(1)","wait('role=launcher width=1024 height=768 maximized=1 activated=1');time.sleep(1)")
 expected=expected.replace("    if cold:\n","    fresh('ZUNO_DESKTOP PAGE id=0',lambda:click(356,740))\n    if cold:\n",1)
 assert expected==derived

 for arch in ['arm64','amd64']:
  assert (E/f'{arch}-controller.exit').read_text().strip()=='0'
  for tag in ['normal-plain-r2','normal-persistence-r2']:
   assert (E/f'{arch}-{tag}-runtime.exit').read_text().strip()=='0'
   record=json.loads((E/f'{arch}-{tag}.json').read_text());log=E/f'{arch}-{tag}.serial.log';s=log.read_text(errors='replace')
   assert record['result']=='verified' and digest(log)==record['serial_sha256'] and record['QA_protocol_bytes']==0
   assert record['M152_reverse_Tab_and_visible_General_focus'] and record['report_reopened']
   assert record['cold_persistence']==('persistence' in tag)
   cmd=record['command'];assert '-fsdev' not in cmd and '-virtfs' not in cmd and cmd[cmd.index('-nic')+1]=='none'
   assert cmd[cmd.index('-m')+1]=='1024' and cmd[cmd.index('-smp')+1]=='2'
   assert any('a1-r2-'+arch+'/normal-plain-r2.img' in c for c in cmd)
   for marker in ['HEALTHY slot=A','ZUNO_INPUT_READY selected=0 layouts=6','ZUNO_M1410 REPORT_', 'ZUNO_M152_SETTINGS_FOCUS index=6','AUTH_DENIED','AUTH_SUCCESS']:
    if marker=='ZUNO_M1410 REPORT_' and 'persistence' in tag:continue
    assert marker in s,(arch,tag,marker)
   assert s.count('AUTH_DENIED')==1 and s.count('AUTH_SUCCESS')==1
   for bad in ['M12_AGENT_READY','M147_DIAGNOSTIC_TOOLS','Started zuno-m9-test.service','Kernel panic','segfault at','Out of memory:','BUG: finalizing a layer']:assert bad not in s,(arch,tag,bad)
   shots=list(E.glob(f'{arch}-{tag}-*.png'));assert len(shots)>=10
   for p in shots:assert p.read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
   cases[arch+'/'+tag]={'result':'verified','serial_sha256':record['serial_sha256'],'screenshots':len(shots),'QA_protocol_bytes':0,'cold_persistence':record['cold_persistence']}
 assert json.loads((E/'masters-unchanged.json').read_text())['result']=='verified'
 for arch in ['arm64','amd64']:
  r=json.loads((E/f'a1-r2-{arch}-readback.json').read_text());assert r['reads']==2
  p=Path(r['path']);assert not p.stat().st_mode&0o222 and p.stat().st_size==r['bytes'] and re.fullmatch(r'[0-9a-f]{64}',r['sha256'])
 (E/'ordinary-audit.json').write_text(json.dumps({'result':'verified','cases':cases,'scope':'Independent serial/command/controller/frozen-readback-record audit (two complete reads performed by runner, no third bulk read); no new filesystem decryption audit or RAM/boot measurement'},indent=2)+'\n')
 print('A1_ORDINARY_AUDIT_PASS')
if __name__=='__main__':main()
