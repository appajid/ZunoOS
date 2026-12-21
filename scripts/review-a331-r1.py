from pathlib import Path
import json,hashlib,subprocess
E=Path('evidence/a3.3.1-r1');assert not (E/'verified-results.json').exists(),'Use a fresh review identity'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
r=json.loads((E/'review-inputs.json').read_text())
for n,h in r['inputs'].items():assert sha(E/'input-snapshots'/n)==h
policy=json.loads(Path('config/release-trust/contract-v1.json').read_text());matrix=json.loads((E/'acceptance-matrix.json').read_text())
# Review of cross-artifact consistency, not a shipping admission/crypto verifier.
assert policy['status']=='design-only-not-enforced' and policy['real_public_fingerprints']=={}
assert policy['architectures']==['amd64','arm64'] and policy['custody']['managed_signing_ready'] is False
assert policy['custody']['owner'] is None and policy['custody']['backup_owner'] is None
assert set(policy['domains']['alpha']['trusts']).isdisjoint(policy['domains']['beta']['trusts'])
assert policy['proposed_rauc']['check-purpose']=='codesign' and policy['proposed_rauc']['check-crl'] is True and policy['proposed_rauc']['use-bundle-signing-time'] is False
assert all(c['result']=='pending' and c['architectures']==['amd64','arm64'] for c in matrix['cases']) and len(matrix['cases'])==20 and len({c['id'] for c in matrix['cases']})==20
assert matrix['runtime_cases_executed_this_phase']==0
text=Path('docs/A3.3.1-Trust-Contract.txt').read_text()
for name in ['1. Trust domains','2. Custody','3. Artifact authentication','4. Candidate RAUC','5. Rollback','6. Rotation','7. Footprint']:assert name in text
for url in ['https://rauc.readthedocs.io/en/v1.13/advanced.html#security','https://rauc.readthedocs.io/en/v1.13/reference.html#keyring-section']:assert url in text
sources=[{'url':'https://rauc.readthedocs.io/en/v1.13/advanced.html#security','consulted':'2026-11-22','role':'version-pinned CMS/X509 and CA/purpose capabilities; ZunoOS policy is proposed'}, {'url':'https://rauc.readthedocs.io/en/v1.13/reference.html#keyring-section','consulted':'2026-11-22','role':'version-pinned keyring purpose/time/CRL/version-floor options; target qualification pending'}, {'url':'https://rauc.readthedocs.io/en/v1.13/integration.html','consulted':'2026-11-22','role':'bundle/boot integration boundaries'}]
(E/'sources.json').write_text(json.dumps({'primary_sources':sources,'newer_latest_docs_not_target_proof':True,'full_upstream_pages_not_republished':True},indent=2)+'\n')
report='''ZunoOS A3.3.1 — design review results,22 November2026
STATUS: VERIFIED CONTRACT CONSISTENCY ONLY; RUNTIME TRUST GATE OPEN

Deliverables: docs/A3.3.1-Trust-Contract.txt, config/release-trust/contract-v1.json,
evidence/a3.3.1-r1/acceptance-matrix.json. Twenty acceptance scenarios are PLANNED
for both ABIs, not executed. Source/config/provenance review and cross-document
consistency checks passed. Primary RAUC1.13 references were checked; latest1.15
options were not assumed to work on the retained1.13 patched base.

Observed gaps: current engineering keyring path and verity format do not by
themselves establish explicit codesign/CRL/floor settings, release-domain
separation, signed installer indexes, managed custody or firmware boot trust.
The existing kernel-status backport does not qualify new crypto policies.
No private key contents were inspected or assigned; no keys/certificates were
created, imported, rotated, revoked or signed. No current RAUC configuration,
source binary/root/service, disk credentials/header backup, USB or OS image
changed. No QEMU/native/cryptographic/runtime tests or new measurements ran.
No runtime policy validator was implemented; the review script only checks
consistency of the design artifacts and pending acceptance state.

Decisions: separate development/qualification/Alpha/Beta/rescue trust roles,
offline encrypted root custody, no release key share into builders, independently
bound public anchors, RAUC/CMS mechanisms and on-demand verification. Verify
signatures before trusting an artifact index or taking install side effects.
Pin purpose/clock/CRL/version/architecture/role policy; fail closed on ambiguity.
Preserve healthy boot availability and data; no signature-bypass rescue. Treat
fallback and external old-bundle admission separately. Rotation/revocation must
cover active/fallback/rescue, with explicit limits for snapshots and untrusted
physical boot. LUKS/PAM keys are not release-signing keys. No hardware antirollback
or verified-boot claim is created. Owner/backup roles and real anchors remain
unbound, so managed signing is intentionally not ready.

Next: A3.3.2 isolated disposable PKI and actual verification/refusal qualification
on both native ABIs in QEMU; no production key needed. A3.3.3 then binds and
qualifies custody/bootstrap/rotation/incident recovery. A3.2 C1/C2 consume those
results and C3 remains open, alongside A2/A4 and Alpha hardening/Beta gates.
Physical ARM64/current hardware pending; x86-beta may keep ARM QEMU-only. Existing
readiness checker gate statuses are not promoted by this design. Preserve all
prior masters/profiles/backups/key paths; Google Drive remains closed.
'''
Path('docs/A3.3.1-results.txt').write_text(report)
note='''\n\nA3.3.1 trust contract —22 November2026
Design/source review and artifact consistency complete; runtime trust OPEN.
Contract: docs/A3.3.1-Trust-Contract.txt; machine policy config/release-trust/
contract-v1.json;20 acceptance cases PLANNED on both ABIs, none executed.
Retained RAUC1.13 base/options checked against versioned official docs. Separate
Dev/qualification/Alpha/Beta/rescue identities, offline custody, authenticated
index/bundle admission, purpose/time/CRL/version policy, active/fallback/rescue
rotation convergence and boot/physical limits specified. Real fingerprints and
custodians unbound; no keys created/read/rotated, no OS/keyring/LUKS/USB changes,
new service, QEMU/native/crypto test or footprint claim. Next A3.3.2 disposable
PKI and real verify/refusal qualification on both QEMU ABIs, then A3.3.3 custody/
rotation. Full A3.3/A3.2 C1..C3/A2/A4/Alpha/Beta remain OPEN; physical ARM pending.
Canonical evidence/a3.3.1-r1; local engineering publication releases/A3.3.1.
Preserve current development profiles/keys and all old artifacts.\n'''
for n in ['AGENTS.md','README.md','docs/milestones.md','docs/A3-plan.txt','docs/Release-Readiness-Checklist.txt','docs/Beta-Readiness-Status-2026-11-22.txt']:
 with Path(n).open('a') as f:f.write(note)
p=Path('docs/Beta-Readiness-Status-2026-11-22.txt');text=p.read_text().replace('Next recommended increment: A3.3.1 trust/custody/verification contract to inform\nC1/C2.', 'A3.3.1 contract review is complete; no runtime trust enforcement is qualified.\nNext: A3.3.2 isolated PKI/actual crypto refusal and dual-QEMU verification, then\nA3.3.3 custody/rotation. These inform C1/C2.');p.write_text(text)
docs=[Path(n) for n in ['docs/A3.3.1-Trust-Contract.txt','docs/A3.3.1-results.txt','config/release-trust/contract-v1.json','AGENTS.md','README.md','docs/milestones.md','docs/A3-plan.txt','docs/Release-Readiness-Checklist.txt','docs/Beta-Readiness-Status-2026-11-22.txt']]
(E/'source-identity.json').write_text(json.dumps({'git_HEAD':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'uncommitted_snapshot':True,'review_script_sha256':sha(Path(__file__)),'product_changes':False},indent=2)+'\n')
(E/'verified-results.json').write_text(json.dumps({'status':'verified bounded A3.3.1 trust design review; runtime gate open','date':'2026-11-22','policy_schema':1,'planned_cases':20,'planned_architectures':['amd64','arm64'],'runtime_cases_executed':0,'new_QEMU_runs':0,'native_builds':0,'keys_created_or_read':False,'OS_changes':False,'default_growth_bytes':0,'managed_custody_ready':False,'A3_3_gate_closed':False,'Alpha_Beta_approved':False,'physical_ARM64':'pending','USB':'unchanged','document_sha256':{str(p):sha(p) for p in docs}},indent=2)+'\n')
print('A331_CONTRACT_CONSISTENCY_PASS; CRYPTO_RUNTIME_UNVERIFIED')
