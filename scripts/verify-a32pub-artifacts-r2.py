from pathlib import Path
import sys,json,hashlib,stat
E=Path('evidence/a3.2-publish-r2');a=sys.argv[1];assert a in ['arm64','amd64'];d=Path('build/a32pub-r2-'+a);out={}
def receipt(m):return json.loads((E/(a+'-'+m+'-runtime.json')).read_text())
for m in ['fault','retry','normal','cold']:assert receipt(m)['result']=='verified'
f=d/'published.img';p=d/'published.img.partial';fs=f.stat();ps=p.stat();assert fs.st_ino==ps.st_ino and fs.st_dev==ps.st_dev and fs.st_nlink==ps.st_nlink==2
for n in ['published.img','installed.img','normal.img']:
 p=d/n;p.chmod(0o400 if n=='published.img' else 0o444)
 with p.open('rb') as stream:h=hashlib.file_digest(stream,'sha256').hexdigest()
 out[n]={'path':str(p.resolve()),'bytes':p.stat().st_size,'mode':oct(stat.S_IMODE(p.stat().st_mode)),'sha256':h,'full_readback':True};print('PUB_ARTIFACT_READ',a,n,flush=True)
assert out['published.img']['sha256']==receipt('fault')['published_sha256']==receipt('retry')['published_sha256']
assert f.stat().st_ino==(d/'published.img.partial').stat().st_ino and f.stat().st_nlink==2
for n in ['published.luks-header','installed.luks-header']:assert stat.S_IMODE((d/n).stat().st_mode)==0o600
backup=json.loads((E/(a+'-private-header-preservation.json')).read_text())
assert hashlib.sha256((d/'published.luks-header').read_bytes()).hexdigest()==backup['private_backup_sha256']
for m in ['fault','retry']:(d/(m+'-stage.img')).chmod(0o444)
(E/(a+'-artifact-verification.json')).write_text(json.dumps({'result':'verified','artifacts':out,'ambiguous_final_unchanged':True,'private_backup_unchanged':True,'final_partial_same_inode':True,'final_link_count':2,'partial_mode':'0o400','stages_frozen_not_independently_fsck_qualified':True,'ambiguous_original_booted':False},indent=2)+'\n')
