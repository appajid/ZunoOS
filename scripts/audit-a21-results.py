from pathlib import Path
import json,hashlib,re,statistics,datetime
E=Path('evidence/a2.1-r4');X=Path('evidence/a2.1-r6')
expected={'real-pam-one-session-across-locks','denied-unlock-does-not-poison-session-cleanup','wrong-initial-password','unauthorized-peer','malformed-overlong-NUL','expired-real-account','locked-real-account','absolute-authentication-deadline','no-follow-owner-lock','partial-session-unwind','partial-credentials-unwind','close-failure-reported','client-EOF-cleanup','graceful-signals-cleanup','duplicate-owner-refused','SIGKILL-EOF-lock-release-NOT-PAM-cleanup'}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
refs={};results={}
ready=json.loads((E/'runtime-ready-r6.json').read_text())
for n,h in ready['product_sources'].items():assert sha(Path(n))==h;refs[n]=h
assert sha(Path('scripts/run-a21-r6.py'))==ready['controller_sha256']
assert json.loads((E/'compiler-shutdown-final.json').read_text())['root_readonly']
assert 'No errors' in (E/'compiler-container-check.txt').read_text()
assert Path('evidence/a2.1-r3/prepare-pilot-recovery.json').exists()
old=json.loads(Path('evidence/m15.2-r1/artifact-readback.json').read_text())['files']
for a,folder,profile in [('arm64',E,'a21-r6-arm64'),('amd64',X,'a21-r9-amd64')]:
 r=json.loads((folder/f'{a}-runtime.json').read_text());p=folder/f'{a}.serial.log';assert r['result']=='verified' and sha(p)==r['serial_sha256'];s=p.read_text(errors='replace')
 before,after=s.split('A2_BEFORE_RESULT=134',1)
 assert before.count('Assertion')==1 and 'recvline(c)=="BYE"' in before
 assert re.findall(r'A2_CASE_PASS ([^\s]+)',before)==['real-pam-one-session-across-locks']
 groups=re.findall(r'A2_CASE_PASS ([^\s]+)',after);assert len(groups)==16 and set(groups)==expected
 assert 'Assertion' not in after and 'A2_TEST_RESULT unit=0 before=134 real=0' in after
 assert 'A2_SHADOW_ORIGINAL_UNCHANGED' in after and 'A2_REAL_PAM_BACKEND_PASS' in after
 assert 'A2_LIFETIME_UNIT_PASS' in before and 'KERNEL=7.3.4-zuno-m12 PAGE_SIZE=4096' in before
 assert 'libpam0g:'+a+'\t1.7.0-5' in s
 for marker in ['AUTH_DENIED','AUTH_SUCCESS','WINDOW_REQUEST','reboot: Power down']:assert marker in after,(a,marker)
 assert s.count('AUTH_DENIED')==1 and s.count('AUTH_SUCCESS')==1
 for secret in ['M12LoginPassword42','wrong123']:assert secret not in s
 pss=list(map(int,re.findall(r'A2_HELPER_PSS_KIB (\d+)',after)));ticks=list(map(int,re.findall(r'A2_HELPER_IDLE_TICKS (\d+)',after)))
 assert len(pss)==3 and max(pss)<=12288 and ticks==[0]
 assert 'A2_PAM op=session.close result=6' in after
 cmd=r['command'];assert cmd[cmd.index('-m')+1]=='1024' and cmd[cmd.index('-smp')+1]=='2' and cmd[cmd.index('-nic')+1]=='none'
 assert any('path='+str(Path('build',profile,'tools').resolve()) in c for c in cmd)
 d=Path('build')/profile
 for name,info in ready['profiles'][a]['ELF'].items():assert sha(d/'tools'/name)==info['sha256']
 # Independently audit the actual booted A-slot compressed payload against the
 # accepted M15.2 bytes, without decrypting or claiming a new user-state audit.
 ref=old[str(Path(f'build/m152-r1-{a}/root-v1.squashfs').resolve())];h=hashlib.sha256()
 with (d/'case.img').open('rb') as f:
  f.seek(194*1024**2);left=ref['bytes']
  while left:
   block=f.read(min(left,1024**2));assert block;h.update(block);left-=len(block)
 assert h.hexdigest()==ref['sha256']
 results[a]={'result':'verified','runtime_profile':profile,'backend_groups':groups,'helper_bytes':ready['profiles'][a]['ELF']['session-owner']['bytes'],'helper_PSS_KiB':pss,'median_helper_PSS_KiB':statistics.median(pss),'one_second_idle_cpu_ticks':ticks,'ordinary_payload_unchanged':True,'payload_A_sha256':h.hexdigest(),'runtime_serial_sha256':sha(p),'diagnostic_only':True}
 for f in folder.iterdir():
  if f.is_file():refs[str(f)]=sha(f)
# Exact before/after native unit regression on both ABIs.
native=(E/'native-build.log').read_text();assert native.count('A2_BEFORE_END_STATUS_FAILED_AS_EXPECTED')==2 and native.count('A2_LIFETIME_UNIT_PASS')==2 and native.count('isolated.end_status==0')==2
for p in Path('auth/session').rglob('*'):
 if p.is_file():refs[str(p)]=sha(p)
(E/'functional-audit.json').write_text(json.dumps({'result':'verified','results':results,'refs':refs,'scope':'native backend + original GUI regression only; not full desktop login/provisioning'},indent=2)+'\n')
print('A21_FUNCTIONAL_AUDIT_PASS', {a: v['median_helper_PSS_KiB'] for a,v in results.items()})
