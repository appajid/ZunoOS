from pathlib import Path
import json,hashlib
E=Path('evidence/m15.1-input-v1');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();rows={}
for a in ['arm64','amd64']:
 sdk=Path('/var/tmp/zuno-compiler.m4-'+a);source={}
 for p in Path('hardware-native').iterdir():
  if p.is_file():assert p.read_bytes()==(sdk/'src-m151-input-v4'/p).read_bytes();source[str(p)]=sha(p)
 p=Path('compositor/input/keyboard.cpp');assert p.read_bytes()==(sdk/'src-m151-input-v4/module/keyboard.cpp').read_bytes();source[str(p)]=sha(p)
 module=sha(sdk/'out-m151-input-v4/keyboard.so');assert module==sha(sdk/'out-m151-input-v3/keyboard.so');assert module==json.loads((E/f'{a}-native-products.json').read_text())['keyboard_module']['sha256']
 assert json.loads((E/f'{a}-r3-headless-protocol.json').read_text())['result']=='verified'
 rows[a]={'compiled_sources':source,'module_matches_R3_real_Weston_protocol_tests':True,'module_sha256':module}
(E/'compiled-source-provenance.json').write_text(json.dumps({'result':'verified','architectures':rows},indent=2)+'\n');print('INPUT_COMPILED_SOURCE_PROVENANCE_PASS')
