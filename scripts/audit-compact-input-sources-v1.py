from pathlib import Path
import json,hashlib,shutil
E=Path('evidence/m15.1-input-menu-v1');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();rows={}
for a in ['arm64','amd64']:
 sdk=Path('/var/tmp/zuno-compiler.m4-'+a);source={}
 for p in Path('hardware-native').iterdir():
  if p.is_file():assert p.read_bytes()==(sdk/'src-m151-input-menu-v5'/p).read_bytes();source[str(p)]=sha(p)
 p=sdk/'src-m151-input-menu-v5/bridge.cpp';assert p.read_bytes()==Path('tests/m151-input-menu/bridge.cpp').read_bytes()
 result=json.loads((E/f'{a}-r5-bus-policy.json').read_text());assert result['production_policy_sha256']==sha('config/input/session-bus-menu-v1.conf')
 rows[a]={'compiled_sources':source,'compiled_policy_probe_sha256':sha(p),'product_sha256':sha(sdk/'out-m151-input-menu-v5/product/zuno-settings')}
 assert rows[a]['product_sha256']==json.loads((E/f'{a}-native-product.json').read_text())['sha256']
(E/'compiled-source-provenance.json').write_text(json.dumps({'result':'verified','architectures':rows},indent=2)+'\n');print('COMPACT_COMPILED_SOURCES_PASS')
