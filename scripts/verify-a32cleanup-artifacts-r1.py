from pathlib import Path
import sys,json,hashlib,stat
E=Path('evidence/a3.2-cleanup-r1');a=sys.argv[1];assert a in ['arm64','amd64'];d=Path('build/a32cleanup-r1-'+a);out={}
def receipt(m):return json.loads((E/(a+'-'+m+'-runtime.json')).read_text())
for m in ['unlinkfail','syncfail','retry','normal','cold']:assert receipt(m)['result']=='verified'
f=d/'unlinkfail.img';p=d/'unlinkfail.img.partial';fs=f.stat();ps=p.stat();assert fs.st_ino==ps.st_ino and fs.st_dev==ps.st_dev and fs.st_nlink==ps.st_nlink==2
assert not (d/'syncfail.img.partial').exists() and (d/'syncfail.img').stat().st_nlink==1
for n in ['unlinkfail.img','syncfail.img','installed.img','normal.img']:
 p=d/n;p.chmod(0o400 if n in ['unlinkfail.img','syncfail.img'] else 0o444)
 with p.open('rb') as stream:h=hashlib.file_digest(stream,'sha256').hexdigest()
 out[n]={'path':str(p.resolve()),'bytes':p.stat().st_size,'mode':oct(stat.S_IMODE(p.stat().st_mode)),'sha256':h,'full_readback':True};print('CLEANUP_ARTIFACT_READ',a,n,flush=True)
for c in ['unlinkfail','syncfail']:
 assert out[c+'.img']['sha256']==receipt(c)['retained'][c]['image_sha256']==receipt('retry')['retained'][c]['image_sha256']
 p=d/(c+'.luks-header');assert stat.S_IMODE(p.stat().st_mode)==0o600
 assert hashlib.sha256(p.read_bytes()).hexdigest()==receipt(c)['retained'][c]['header_sha256']==receipt('retry')['retained'][c]['header_sha256']
assert f.stat().st_ino==(d/'unlinkfail.img.partial').stat().st_ino and f.stat().st_nlink==2
assert stat.S_IMODE((d/'installed.luks-header').stat().st_mode)==0o600
for m in ['unlinkfail','syncfail','retry']:(d/(m+'-stage.img')).chmod(0o444)
(E/(a+'-artifact-verification.json')).write_text(json.dumps({'result':'verified','artifacts':out,'ambiguous_finals_unchanged':True,'private_backups_unchanged':True,'unlink_case_final_partial_same_inode':True,'unlink_case_link_count':2,'sync_case_partial_absent':True,'sync_case_link_count':1,'stages_frozen_not_independently_fsck_qualified':True,'ambiguous_originals_booted':False},indent=2)+'\n')
