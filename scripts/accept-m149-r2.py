from pathlib import Path
import hashlib,json,re,datetime
E=Path('evidence/m14.9-r1');refs={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):
 p=Path(p);refs[str(p)]=sha(p);return json.loads(p.read_text())
def zero(p):
 p=Path(p);assert p.read_text().strip()=='0',p;refs[str(p)]=sha(p)
assert (E/'compiler-audits.exit').read_text().strip()=='1'
for n,h in load(E/'audit-inputs-r2.json').items():assert sha(n)==h,n
assert load(E/'reference-integrity-r2.json')['result']=='verified'
zero(E/'all-audits.exit');zero(E/'compiler-prepare.exit');zero(E/'compiler-audits-r2.exit');zero(E/'compiler-container-check.exit')
assert load(E/'compiler-shutdown.json')['root_remounted_read_only'];assert load(E/'compiler-loop-final.json')['result']=='unchanged defaults verified'
unchanged=load(E/'unchanged-production-inputs.json');assert unchanged['result']=='verified'
for n,h in {**unchanged['files'],**unchanged['inherited_proof_sha256'],**load(E/'runtime-inputs.json')}.items():assert sha(n)==h,n
assert load(E/'input-clones.json')['result']=='verified'
images=load(E/'visual-review.json');assert images['result']=='verified'
for n,h in images['images'].items():assert sha(n)==h,n
artifacts=load(E/'artifact-readback.json');assert artifacts['result']=='verified' and artifacts['two_complete_reads'] and len(artifacts['files'])==4
results={}
for a in ['arm64','amd64']:
 zero(E/f'{a}-runtime.exit');zero(E/f'{a}-prepared.exit');flows={}
 for flow in ['candidate-first','candidate-cold','candidate-recovery','fallback-first','fallback-cold']:
  zero(E/f'{a}-{flow}-runtime.exit');r=load(E/f'{a}-{flow}.json');assert r['result']=='verified' and r['QA_protocol_bytes']==0 and r['normal_initrd_no_shares']
  assert '-fsdev' not in r['command'] and '-virtfs' not in r['command'];p=E/f'{a}-{flow}.serial.log';assert sha(p)==r['serial_sha256'];s=p.read_text(errors='replace');refs[str(p)]=sha(p)
  for bad in ['M12_AGENT_READY','M147_DIAGNOSTIC_TOOLS','zuno-m147-observer.service','Kernel panic','You are in emergency mode','Segmentation fault','segfault at','BUG: finalizing a layer','Out of memory: Killed process']:assert bad not in s,(a,flow,bad)
  first=flow.endswith('-first');fallback=flow.startswith('fallback');slot='A' if fallback else 'B';v='v1' if fallback else 'v2';state='pending' if fallback else 'ready'
  assert f'HEALTHY slot={slot} version={v}' in s and f'CONFIRM_MARKED slot={slot} direct_dbus=1' in s
  assert s.count('AUTH_DENIED')==int(first) and s.count('AUTH_SUCCESS')==int(first)
  assert f'DOCUMENT_OPEN bytes={len(r["content"])}' in s and s.count('ZUNO_M148 SYSTEM_SNAPSHOT valid=1')==2 and 'SYSTEM_SNAPSHOT valid=0' not in s
  for record in re.findall(r'ZUNO_M148 SYSTEM_SNAPSHOT valid=1 ([^\r\n]+)',s):assert f'version={v} slot={slot} update={state} source=A' in record and 'arch='+('aarch64' if a=='arm64' else 'x86_64') in record
  assert 'reboot: Power down' in s
  if fallback and first:
   assert r['encrypted_unlocks']==2 and s.index('GRUB_SELECT slot=B')<s.index('HEALTH_FAILED slot=B version=badboot')<s.index('GRUB_SELECT slot=A')<s.index('HEALTHY slot=A')
   assert 'CONFIRM_MARKED slot=B' not in s and 'HEALTHY slot=B' not in s
  else:assert r['encrypted_unlocks']==1
  if first:
   for marker in ['FILE_ACTION kind=5 ok=1','role=settings width=1024 height=768 maximized=1','role=settings width=800 height=680 maximized=0','M5_PORTAL_GRANTED file=welcome.txt readonly=1','FILE_READ opened=1']:assert marker in s,(a,flow,marker)
  flows[flow]='verified'
 for c in ['candidate','fallback']:
  zero(E/f'{a}-{c}-audit.exit')
  for suffix in ['state-audit','gpt-audit','slots-audit']:assert load(E/f'{a}-{c}-{suffix}.json')['result']=='verified'
  assert (E/f'{a}-{c}-prepared-grub.cfg').read_bytes()==(E/f'{a}-{c}-final-grub.cfg').read_bytes()
  cfg=(E/f'{a}-{c}-final-grub.cfg').read_text();assert 'initrd ($sysroot)/boot/zuno-initrd' in cfg and not any(x in cfg for x in ['zuno.qa','m147-observer','m13-initrd'])
  p=Path(f'build/m149-r1-{a}/{c}.img');assert p.stat().st_mode&0o222==0 and str(p.resolve()) in artifacts['files']
 results[a]={'flows':flows,'profile':f'm149-r1-{a}','product_root_growth_bytes':0,'product_native_growth_bytes':0,'new_background_services':0,'kernel':'7.3.4-zuno-m12','resource_scope':'M14.8 diagnostic RAM/CPU results inherited; no new controlled idle or boot-speed measurement'}
(E/'verified-results.json').write_text(json.dumps({'status':'M14.9 observer-free candidate boot and persistence verified','date':datetime.datetime.now().astimezone().isoformat(),'results':results,'production_release_approved':False,'physical_ARM64':'pending','physical_ThinkPad_M14':'pending','USB':'unchanged','scope':'Ten normal-initrd/no-share/no-observer QEMU workflows; healthy B save/cold/recovery chain and failed-B to A save/cold chain per ABI. Candidates pre-staged during accepted M14.8 diagnostic runs.','limits':['Not fully uninstrumented A-side installation or migration qualification','M14.8 product payloads unchanged; protection and prior resource proofs inherited through exact payload identity','No production trust/credential/verified-boot, complete login lifetime or general same-UID/traffic confidentiality certification','No new Windows/macOS/mobile, physical hardware, suspend or performance benchmark qualification'],'evidence_sha256':refs},indent=2)+'\n');print('M149_ACCEPTANCE_PASS')
