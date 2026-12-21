from pathlib import Path
import subprocess,json,hashlib,shutil,time
E=Path('evidence/c1-r1')
def run(x,**kw):return subprocess.run(x,check=True,**kw)
for a in ['arm64','amd64']:
 d=Path('build/c1-r2-'+a).resolve();sdk=Path('/var/tmp/zuno-compiler.m4-'+a);exe=sdk/'usr/sbin/veritysetup'
 if not exe.exists():
  with exe.open('wb') as f:run(['unsquashfs','-cat','build/a32abrollback-r2-'+a+'/root-v1.squashfs','usr/sbin/veritysetup'],stdout=f)
  exe.chmod(0o755)
 run(['chroot',str(sdk),'/usr/sbin/veritysetup','--version'],stdout=subprocess.DEVNULL)
 policy=sdk/'usr/lib/zunoos/trust/update';policy.mkdir(parents=True,exist_ok=True);(sdk/'state/rauc').mkdir(parents=True,exist_ok=True);(sdk/'etc/rauc').mkdir(parents=True,exist_ok=True);(sdk/'etc/rauc/system.conf').touch(exist_ok=True)
 end=time.monotonic()+1800
 while not (d/'preflight-large-only.raucb').exists() or not (E/(a+'-large-preflight-fixture.json')).exists():assert time.monotonic()<end;time.sleep(1)
 mounts=[]
 try:
  for src,dst in [(d/'policy',policy),(d/'rauc.conf',sdk/'etc/rauc/system.conf'),(Path('/dev'),sdk/'dev'),(Path('/proc'),sdk/'proc'),(Path('/sys'),sdk/'sys')]:run(['mount','--bind',str(src),str(dst)]);mounts.append(dst)
  staged=sdk/'state/rauc/local-candidate.raucb';shutil.copyfile(d/'preflight-large-only.raucb',staged);staged.chmod(0o600);start=time.monotonic();p=subprocess.run(['chroot',str(sdk),'/out-c1-r3/zuno-trust','verify-staged'],capture_output=True,text=True,timeout=600);(E/(a+'-large-preflight.log')).write_text(p.stdout+p.stderr);assert p.returncode==0,(a,p.stdout,p.stderr)
  with staged.open('r+b') as f:f.seek(4096);b=f.read(1);f.seek(4096);f.write(bytes([b[0]^1]))
  bad=subprocess.run(['chroot',str(sdk),'/out-c1-r3/zuno-trust','verify-staged'],capture_output=True,text=True,timeout=600);(E/(a+'-large-tamper-preflight.log')).write_text(bad.stdout+bad.stderr);assert bad.returncode==2 and 'VERIFIED' not in bad.stdout
  staged.unlink();(E/(a+'-large-preflight.json')).write_text(json.dumps({'result':'verified full-size staged admission and full-payload tamper refusal','valid_exit':p.returncode,'tampered_exit':bad.returncode,'seconds_for_both':round(time.monotonic()-start,3),'veritysetup_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'fixture_is_verify_only_never_install':True},indent=2)+'\n')
 finally:
  for x in reversed(mounts):run(['umount',str(x)])
 print('C1_FULL_SIZE_PREFLIGHT_PASS',a,flush=True)
