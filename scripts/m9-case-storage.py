#!/usr/bin/env python3
"""Prepare or independently audit disposable M9 images in the Linux builder."""
import sys,subprocess,json,hashlib,tempfile,shutil
from pathlib import Path
mode,arch,case,label=sys.argv[1:];repo=Path(__file__).resolve().parents[1];out=repo/f'build/m9-{arch}';image=out/f'{case}.img'
assert mode in ('prepare','audit') and arch in ('amd64','arm64')
assert case in ('baseline','valid','bad-signature','wrong-arch','failed-boot','interrupted')
def run(*args):return subprocess.check_output(args,text=True).strip()
def sha_region(offset,n):
 h=hashlib.sha256()
 with image.open('rb') as f:
  f.seek(offset)
  while n:
   b=f.read(min(n,4194304));assert b;h.update(b);n-=len(b)
 return h.hexdigest()
loop=run('losetup','--find','--show','--partscan',str(image));mounts=[]
t=tempfile.mkdtemp()
try:
 if True:
  state=Path(t)/'state';boot=Path(t)/'boot';state.mkdir();boot.mkdir()
  for part,d in ((6,state),(3,boot)):
   run('mount','-o','rw' if mode=='prepare' else 'ro',loop+f'p{part}',str(d));mounts.append(d)
  if mode=='prepare':
   (state/'m9-test-case').write_text(case+'\n');(state/'m9-test-phase').unlink(missing_ok=True);run('sync');print('M9_CASE_PREPARED',arch,case)
  else:
   meta=json.loads((out/'system-image-hashes.json').read_text());a=meta['v1'];assert sha_region(194*1048576,a['bytes'])==a['sha256'],'active factory root changed'
   token=(state/'user/persistence-token').read_text();schema=(state/'schema').read_text();note=(state/'zuno-user/update-persistence.txt').read_text()
   assert token=='ZUNO_M9_PERSISTENT_DATA_V1\n' and schema=='1\n' and note=='This native user file must survive updates and fallback.\n'
   env=run('grub-editenv',str(boot/'grub/grubenv'),'list');log='\n'.join(p.read_text(errors='replace') for p in sorted((repo/'evidence/m9').glob(label+'-*.serial.log')))
   assert f'PASS case={case}' in log
   b_hash=None
   if case in ('valid','failed-boot'):
    kind='v2' if case=='valid' else 'badboot';m=meta[kind];b_hash=sha_region(1218*1048576,m['bytes']);assert b_hash==m['sha256']
    if case=='valid':assert 'HEALTHY slot=B version=v2' in log and 'B_TRY=0' in env
    else:assert 'HEALTH_FAILED slot=B' in log and 'HEALTHY slot=A version=v1' in log and 'B_TRY=1' in env
   elif case=='interrupted':
    m=meta['v2'];b_hash=sha_region(1218*1048576,m['bytes']);zero=hashlib.sha256(bytes(m['bytes'])).hexdigest();assert b_hash not in (zero,m['sha256']),'cut must interrupt actual slot write';assert 'HEALTHY slot=A version=v1' in log
   else:
    b_hash=sha_region(1218*1048576,1073741824);h=hashlib.sha256();chunk=bytes(1048576)
    for _ in range(1024):h.update(chunk)
    assert b_hash==h.hexdigest(),'rejected update modified slot B'
    if case!='baseline':
     assert 'COPY_COMPLETE' in log,'rejection occurred before verification'
     if case=='bad-signature':assert 'signature' in log.lower() and ('invalid' in log.lower() or 'verification failed' in log.lower())
     else:assert 'compatible' in log.lower()
   report={'result':'verified','arch':arch,'case':case,'data_preserved':True,'factory_root_prefix_sha256':a['sha256'],'slot_b_checked_sha256':b_hash,'grubenv':env,'serial_pass_marker':True,'scope':'disposable QEMU storage; physical ARM64 pending'}
   (repo/f'evidence/m9/{label}-audit.json').write_text(json.dumps(report,indent=2)+'\n');print('M9_DISK_AUDIT_PASS',arch,case)
finally:
 for d in reversed(mounts):run('umount',str(d))
 run('losetup','-d',loop)
 shutil.rmtree(t)
