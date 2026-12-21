"""Close only bounded A1 engineering evidence, never an OS release gate set."""
from pathlib import Path
import subprocess,sys,json,hashlib,datetime
ROOT=Path(__file__).resolve().parents[1];E=ROOT/'evidence/a1-r2'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 subprocess.run([sys.executable,'scripts/test_release_readiness.py'],cwd=ROOT,stdout=(E/'admission-tests.log').open('w'),stderr=subprocess.STDOUT,check=True)
 audit=json.loads((E/'ordinary-audit.json').read_text());assert audit['result']=='verified' and len(audit['cases'])==4
 review=json.loads((E/'visual-review.json').read_text());assert review['result']=='reviewed' and set(review['architectures'])=={'arm64','amd64'}
 for frames in review['architectures'].values():
  for frame in frames:assert sha(ROOT/frame['path'])==frame['sha256']
 focused=json.loads((ROOT/'evidence/a1-startup-r1/results.json').read_text())
 assert len(focused['cases'])==3 and all(c['original_timing_menu_ack'] and c['qemu_exit']==0 and c['powerdown_complete'] for c in focused['cases'])
 for c in focused['cases']:assert sha(ROOT/f"evidence/a1-startup-r1/cold-{c['case']}.serial.log")==c['serial_sha256']
 assert (E/'startup-recheck.exit').read_text().strip()=='0'
 c=json.loads((E/'candidate.json').read_text());candidate=c['candidate_id']
 proof={'candidate_id':candidate,'gate':'baseline','result':'verified','architectures':['amd64','arm64'],'synthetic':False,'scope':'Four fresh ordinary QEMU GUI/persistence workflows against unchanged M15.2 payload, not full release qualification','evidence':{n:sha(E/n) for n in ['ordinary-audit.json','masters-unchanged.json','input-identities.json','controller-derivation.json','visual-review.json']}}
 (E/'baseline-proof.json').write_text(json.dumps(proof,indent=2)+'\n')
 admissions={}
 for track in ['qemu-alpha','x86-beta','dual-beta']:
  p=E/f'{track}-checklist.json';d=json.loads(p.read_text());g=next(g for g in d['gates'] if g['id']=='baseline')
  g.update(status='passed',remaining='Fresh A1 ordinary QEMU regression passed; hardware and broader release gates remain separate.',proof={'path':'baseline-proof.json','sha256':sha(E/'baseline-proof.json')});p.write_text(json.dumps(d,indent=2)+'\n')
  r=subprocess.run([sys.executable,'scripts/release_readiness.py',str(p),'--track',track,'--candidate',candidate],cwd=ROOT,capture_output=True,text=True)
  assert r.returncode==2 and json.loads(r.stdout)['admission']=='blocked';(E/f'{track}-admission.json').write_text(r.stdout)
  admissions[track]={'exit':2,'blockers':len(json.loads(r.stdout)['blockers'])}
 (E/'admission-integration.json').write_text(json.dumps({'result':'verified','tracks':admissions,'scope':'actual release tracks correctly remain blocked'},indent=2)+'\n')
 refs={str(p.relative_to(ROOT)):sha(p) for p in sorted(E.iterdir()) if p.is_file() and p.name!='verified-results.json'}
 for p in sorted((ROOT/'evidence/a1-startup-r1').iterdir()):
  if p.is_file():refs[str(p.relative_to(ROOT))]=sha(p)
 refs['evidence/a1-r1/failure-review.json']=sha(ROOT/'evidence/a1-r1/failure-review.json')
 for n in ['run-a1-baseline-r2.py','test_a1_ordinary_r2.py','test_m152_ordinary_r2.py','release_readiness.py','test_release_readiness.py','verify-a1-results-r2.py','finalize-a1-r2.py','publish-a1.py','probe-a1-startup.py','queue-a1-startup.py']:
  p=ROOT/'scripts'/n;refs[str(p.relative_to(ROOT))]=sha(p)
 result={'status':'A1 release admission and ordinary baseline verified','date':datetime.datetime.now().astimezone().isoformat(),'candidate_id':candidate,'workflows':audit['cases'],'admission_tests':12,'release_admission':admissions,'focused_ARM_cold_input_rechecks':3,'runtime_payload':'unchanged M15.2; no new packages/services/assets/product binaries','new_ram_or_boot_benchmark':False,'physical_arm64':'pending','physical_current_ThinkPad':'pending','USB':'unchanged','alpha_beta_production_approved':False,'retained_failure':{'review':'evidence/a1-r1/failure-review.json','root_cause':'not established','OS_input_fix_claimed':False,'release_repeatability_gate':'open'},'evidence_sha256':refs}
 (E/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n')
 text='''ZunoOS A1 — release admission and current ordinary baseline verified

A1 is complete as a bounded engineering milestone. It is not an Alpha/Beta
release or production-security approval. Bulk test copies and publication use
Macintosh HD2; accepted M15.2 masters remain unchanged.

Delivered: reconciled release checklist, candidate-bound machine-readable gate
records and an offline admission checker. Historic M15.1/M15.2 desktop labels
remain; original roadmap M15 mobile experiments are deferred. Desktop readiness
uses A1..A6/B1..B2. The documented next engineering step is A2 accounts/session
lifetime, subdivided before implementation.

Twelve host-side admission tests passed, covering missing/duplicate/unknown
gates, pending/bounded/failed status, stale candidate/track binding, missing or
tampered proof, architecture coverage, synthetic proof, malformed records and
path/symlink escape. Synthetic fixtures test checker behavior only. Actual
candidate admission correctly remains blocked: qemu-alpha: 8, x86-beta: 10,
dual-beta: 11 required gates still incomplete. The checker validates supplied
records and hashes; it cannot independently establish the truth of a supplied
acceptance assertion and never grants production approval or signs images.

Four fresh ordinary QEMU workflows passed: first boot plus cold persistence
per architecture. Accepted M15.2 workflow predicates were retained with
new evidence/clone paths plus activated launcher and fresh Home acknowledgement. APFS clones verified against
accepted installed-image hashes before runtime; masters rechecked afterward.
Native UI/skins, wallpaper list, compact keyboard reverse/forward navigation,
focus/maximize/restore, Files note/report saving and reopening, picker grants,
System snapshots/no polling, wrong-password denial and correct PAM unlock
passed. R1 first boot passed but its cold run timed out before input-menu
acknowledgement. R1 logs/screenshots/disks are preserved and unaccepted. R2
adds an explicit activated launcher plus fresh Home pointer acknowledgement
before sending workflow input; this hardens the controller readiness barrier.
Three additional fresh ARM cold clones then passed the original first-input
menu sequence without the Home barrier. The original timeout was not reproduced
in those three focused checks; root cause remains unproven. No OS input fix or
general repeatability guarantee is inferred from successful reruns.
Cold boots reopened the saved note/report/preferences. Independent
host audit checked serial hashes, command lines, acceptance markers, cold
records, no QA-agent/share use, PNG validity and frozen-image readback records
(the runner performed two complete byte reads; no redundant third bulk read). Actual
screenshots were reviewed. No new decrypted-filesystem audit, signed-update,
installer, physical suspend or hardware qualification is claimed.

Profiles: 2CPU/1GiB/noNIC/1024x768 on HD2; ARMvirt EFI/HVF, x86Q35 BIOS/TCG.
No runtime product code/package/service/asset changed: deployed growth zero.
All37 retained M15.2 product-source entries checked against their pinned hashes
also remain unchanged; this is not a new clean product rebuild. Host QEMU and
firmware identities are recorded in environment.json.
No new memory/CPU/boot benchmark. Inherited M15.2 diagnostic idle medians:
ARM64 166.094 MiB / x86-64 230.715 MiB; quiet CPU maxima 0.183% / 0.568%. These are scoped
observations, not ordinary-boot or physical speed measurements. Fixture
credentials/development trust remain and block distribution readiness.

Open gates: real account provisioning/full session lifecycle, production trust
and certified verified boot, fresh ordinary install/encryption/recovery,
accessibility/input/display completeness, representative longer soak/pressure,
current-image Windows scope/integration, supply-chain/asset obligations,
operator guidance, current x86 hardware/Alpha feedback. Physical ARM64 remains
pending without a device; ARM64 development continues in QEMU. No Windows/macOS
or mobile support expansion; USB unchanged.

Evidence: evidence/a1-r2/verified-results.json and exact source/checksum records.
A1 reproduction: docs/A1-reproduction.txt. Local publication is verified
separately by evidence/a1-r2/publication-verification.json.
'''
 (ROOT/'docs/A1-results.txt').write_text(text)
 print('A1_BOUNDED_ACCEPTANCE_PASS')
if __name__=='__main__':main()
