from pathlib import Path
import subprocess,tempfile,shutil,json,hashlib,stat,os
E=Path('evidence/c1-r1')
def run(x,**kw):return subprocess.run(x,check=True,**kw)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def tree(root):
 out={}
 for p in root.rglob('*'):
  st=p.lstat();n=str(p.relative_to(root))
  if p.is_symlink():out[n]={'link':os.readlink(p),'uid':st.st_uid,'gid':st.st_gid}
  elif p.is_file():out[n]={'sha256':sha(p),'bytes':st.st_size,'mode':stat.S_IMODE(st.st_mode),'uid':st.st_uid,'gid':st.st_gid}
 return out
for a in ['arm64','amd64']:
 d=Path('build/c1-r2-'+a);src=Path('build/a32abrollback-r2-'+a)/'root-v1.squashfs';expected=json.loads(Path('evidence/a3.2-abrollback-r2',a+'-payloads.json').read_text());assert sha(src)==expected['roots']['v1']['sha256'];records={}
 with tempfile.TemporaryDirectory(prefix='c1-root-') as td:
  run(['mount','-t','tmpfs','-o','size=1800M','tmpfs',td]);t=Path(td)
  try:
   local=t/'base.squashfs';shutil.copyfile(src,local);root=t/'root';run(['unsquashfs','-no-progress','-d',str(root),str(local)],stdout=subprocess.DEVNULL);local.unlink();before=tree(root)
   for n in ['usr/lib/zunoos/abqa-agent','etc/systemd/system/zuno-abqa.service','etc/systemd/system/multi-user.target.wants/zuno-abqa.service']:
    p=root/n;assert p.exists() or p.is_symlink();p.unlink()
   for b in ['zuno-update','zuno-trust']:run(['install','-m755',str(d/b),str(root/'usr/lib/zunoos'/b)])
   policy=root/'usr/lib/zunoos/trust/update';shutil.copytree(d/'policy',policy)
   for p in [policy.parent,policy]:p.chmod(0o755)
   for p in policy.iterdir():p.chmod(0o644);os.chown(p,0,0)
   shutil.copyfile(d/'rauc.conf',root/'etc/rauc/system.conf');drop=root/'etc/systemd/system/rauc.service.d';drop.mkdir(exist_ok=True);(drop/'10-trust.conf').write_text('[Service]\nExecStart=\nExecStart=/usr/bin/rauc -c /etc/rauc/system.conf service\n')
   assert (root/'usr/sbin/veritysetup').exists(),'veritysetup must already exist in base'
   run(['chroot',str(root),'/usr/bin/zuno-app-runtime','verify'],stdout=subprocess.DEVNULL)
   def pack(name):
    p=t/(name+'.squashfs');run(['mksquashfs',str(root),str(p),'-comp','gzip','-Xcompression-level','1','-b','131072','-processors','2','-noappend','-no-progress'],stdout=subprocess.DEVNULL);dest=d/(name+'.squashfs');assert not dest.exists();shutil.copyfile(p,dest);dest.chmod(0o444);records[name]={'sha256':sha(dest),'bytes':dest.stat().st_size};p.unlink()
   (root/'usr/lib/zunoos/system-version').write_text('1.0.0\n');ordinary=tree(root);diff=sorted(n for n in before.keys()|ordinary.keys() if before.get(n)!=ordinary.get(n));assert all(n.startswith(('usr/lib/zunoos/trust/','etc/systemd/system/rauc.service.d/')) or n in ['usr/lib/zunoos/zuno-update','usr/lib/zunoos/zuno-trust','usr/lib/zunoos/system-version','usr/lib/zunoos/abqa-agent','etc/systemd/system/zuno-abqa.service','etc/systemd/system/multi-user.target.wants/zuno-abqa.service','etc/rauc/system.conf'] for n in diff),diff
   assert not any('abqa' in n for n in ordinary)
   accounts={x.split(':')[0]:x.split(':')[1] for x in (root/'etc/shadow').read_text().splitlines()};assert accounts['root'].startswith(('!','*')) and accounts['zuno'].startswith(('!','*'))
   pack('ordinary-a');(root/'usr/lib/zunoos/system-version').write_text('1.1.0\n');pack('ordinary-b')
   run(['install','-m755','tests/c1-r1/agent.sh',str(root/'usr/lib/zunoos/abqa-agent')]);run(['install','-m755','tests/c1-r1/admission.sh',str(root/'usr/lib/zunoos/c1-admission-tests')]);run(['install','-m644','tests/a32ab-r1/zuno-abqa.service',str(root/'etc/systemd/system/zuno-abqa.service')]);unit=root/'etc/systemd/system/zuno-abqa.service';unit.write_text(unit.read_text().replace('MemoryMax=32M','MemoryMax=64M'));(root/'etc/systemd/system/multi-user.target.wants/zuno-abqa.service').symlink_to('../zuno-abqa.service')
   qa=tree(root);allowed={'usr/lib/zunoos/abqa-agent','usr/lib/zunoos/c1-admission-tests','etc/systemd/system/zuno-abqa.service','etc/systemd/system/multi-user.target.wants/zuno-abqa.service','usr/lib/zunoos/system-version'};assert {n for n in ordinary.keys()|qa.keys() if ordinary.get(n)!=qa.get(n)}<=allowed
   pack('qa-b');(root/'usr/lib/zunoos/system-version').write_text('1.0.0\n');pack('qa-a');(root/'usr/lib/zunoos/system-version').write_text('1.2.0\n');(root/'etc/zunoos-desktop-profile').write_text('c1-qa-deliberate-failed-health\n');pack('qa-badhealth')
   # Build untrusted construction containers only. Host isolated signer replaces these signatures.
   for name,version in [('qa-b','1.1.0'),('ordinary-b','1.1.0'),('qa-badhealth','1.2.0')]:
    content=t/'bundle';content.mkdir();shutil.copyfile(d/(name+'.squashfs'),content/'rootfs.squashfs');(content/'manifest.raucm').write_text(f'[update]\ncompatible=zunoos-c1-{a}-qualification-update\nversion={version}\n[bundle]\nformat=verity\n[image.rootfs]\nfilename=rootfs.squashfs\n');run(['rauc','bundle','--cert=/var/tmp/c1-construction-pki-r1/cert.pem','--key=/var/tmp/c1-construction-pki-r1/key.pem',str(content),str(d/(name+'.construction.raucb'))],stdout=subprocess.DEVNULL);shutil.rmtree(content)
   (E/(a+'-roots.json')).write_text(json.dumps({'result':'assembled; qualification pending','roots':records,'ordinary_changed_paths':diff,'ordinary_components':{n:ordinary[n] for n in diff if n in ordinary},'QA_allowed_delta':sorted(allowed),'shipping_QA_agent_absent':True,'seed_accounts_locked':True,'veritysetup_existing_base_dependency':True,'ordinary_growth_bytes':records['ordinary-a']['bytes']-src.stat().st_size},indent=2)+'\n')
  finally:run(['umount',td])
 print('C1_ROOTS_READY',a,flush=True)
