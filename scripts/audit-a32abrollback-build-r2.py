from pathlib import Path
import hashlib,json
E=Path('evidence/a3.2-abrollback-r2');rows={}
for a in ['arm64','amd64']:
 sdk=Path('/var/tmp/zuno-compiler.m4-'+a)/'src-a32abrollback-r2-updater';rows[a]={}
 for n in ['src/main.rs','Cargo.toml','Cargo.lock','.cargo/config.toml']:
  p=Path('updates-a32abrollback-r2')/n;assert (sdk/n).read_bytes()==p.read_bytes();rows[a][n]=hashlib.sha256(p.read_bytes()).hexdigest()
 assert '13 passed; 0 failed' in (E/(a+'-fixed-native-build.log')).read_text()
 assert '0 passed; 1 failed' in (E/(a+'-old-order-regression.log')).read_text()
(E/'native-source-audit.json').write_text(json.dumps({'result':'verified','source':rows,'native_ABI_tests_each':13,'old_order_model_not_byte_identical_old_binary':True,'real_old_binary_failure_retained':'evidence/a3.2-abrollback-r1/amd64-cut.serial.log'},indent=2)+'\n')
print('NATIVE_SOURCE_AUDIT_PASS')
