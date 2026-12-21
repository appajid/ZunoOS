from pathlib import Path
import hashlib,json,sys,stat
a=sys.argv[1];assert a in ['arm64','amd64'];E=Path('evidence/a3.2-copy-r1');d=Path('build/a32copy-r1-'+a);p=d/'interrupted.img.partial'
assert not (d/'interrupted.img').exists() and not (d/'interrupted.luks-header').exists()
assert p.stat().st_size==2756*1024*1024 and stat.S_IMODE(p.stat().st_mode) in [0o600,0o400]
assert 16*1024*1024<=p.stat().st_blocks*512<64*1024*1024
with p.open('rb') as f,(d/'install-template.img').open('rb') as src:assert f.read(1024*1024)==src.read(1024*1024)
with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
assert h==json.loads((E/(a+'-cut-runtime.json')).read_text())['partial_sha256']
s=(E/(a+'-cut.serial.log')).read_text();assert 'COPY_REAL_WRITE_GATE' in s and 'M12_INSTALL_PHASE copy_verified' not in s and 'COPY_EXIT=' not in s
(E/(a+'-partial-audit.json')).write_text(json.dumps({'result':'verified','bytes':p.stat().st_size,'allocated_bytes':p.stat().st_blocks*512,'sha256':h,'source_prefix_matches':True,'final_header_absent':True,'no_guest_shutdown':True,'not_boot_qualified':True},indent=2)+'\n');print('COPY_PARTIAL_AUDIT_PASS',a)
