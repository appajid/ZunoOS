from pathlib import Path
import json

repo=Path(__file__).resolve().parents[1]
docs=repo/'docs'
result=docs/'C3-results.txt'
s=result.read_text()
s=s.replace('C3 remains open for explicit state-version enforcement and a full graphical\nhealth-confirmed ordinary boot after rescue.','C3 remains open for a full graphical health-confirmed ordinary boot after rescue\nand final publication audit. The explicit state-version boundary is verified; see\ndocs/C3-schema-r1-results.txt and evidence/c3-r1/schema-r1/.')
old='''The intended policy is to accept only the current schema-1-compatible layout,
with no automatic repair, slot promotion, migration or downgrade. The present
GRUB environment does not contain an explicit schema-version field and the
bootloader has not been changed or tested to reject a future/unknown version.
Therefore schema-1-only enforcement is not yet verified; this is a C3 exit item,
not a passed compatibility promise. Arbitrary data/database migration and
downgrade remain out of scope.'''
new='''GRUB accepts explicit STATE_SCHEMA=1 and legacy state where this field is absent
(the compatibility default is version 1), and fails closed for explicit unknown
versions. New image builders write STATE_SCHEMA=1. Both architectures passed
schema-1, versionless-legacy and schema-99 QEMU cases. See
 docs/C3-schema-r1-results.txt. No automatic repair, slot promotion, migration or
downgrade is performed. Arbitrary data/database migration and downgrade remain
out of scope.'''.replace('\n docs/','\ndocs/')
if old in s:s=s.replace(old,new)
assert 'schema-99 QEMU cases' in s
open_exit='''1. Add an explicit boot-state version contract and fail-closed handling for
   unknown versions; update generated templates and test known/unknown versions
   on both ABIs.
2. Run the restored A copies with a graphical QEMU input path through desktop
   health confirmation on both ABIs. Current QMP local-socket control was denied
   by the execution environment, so the serial follow-up is limited to A
   selection and encrypted-state unlock.
3. Publish the completed C3 result only after those checks and a final read-back
   audit on Macintosh HD2.'''
new_exit='''1. Run the restored A copies with a graphical QEMU input path through desktop
   health confirmation on both ABIs. Current QMP local-socket control was denied
   by the execution environment, so the serial follow-up is limited to A
   selection and encrypted-state unlock.
2. Publish the completed C3 result only after those checks and a final read-back
   audit on Macintosh HD2.'''
if open_exit in s:s=s.replace(open_exit,new_exit)
result.write_text(s)
partial=repo/'evidence/c3-r1/partial-results.json'
d=json.loads(partial.read_text())
d['status']='partial'
d['version_policy']='GRUB accepts explicit schema 1 and versionless legacy state via compatibility default 1; explicit unknown versions fail closed before slot selection; verified in six QEMU cases.'
d['schema_version_matrix']={a:{'schema1_accepted_and_unlocked':True,'legacy_versionless_accepted_and_unlocked':True,'unknown_99_refused_before_slot_selection':True} for a in ('amd64','arm64')}
d['desktop_health_confirmed_after_restore']=False
partial.write_text(json.dumps(d,indent=2)+'\n')
milestones=docs/'milestones.md'
t=milestones.read_text().replace('desktop. Explicit schema-version rejection is not implemented or verified.\nC3/A3.2 and Alpha/Beta stay OPEN; physical ARM64 remains pending.','desktop. Explicit schema-1 acceptance and unknown-version refusal were verified\non 24 November. C3/A3.2 and Alpha/Beta stay OPEN; physical ARM64 remains pending.')
section='C3 schema boundary (24 November 2026): verified explicit schema-1 acceptance'
if section not in t:
    t+='''\n\nC3 schema boundary (24 November 2026): verified explicit schema-1 acceptance,
versionless legacy compatibility and schema-99 fail-closed refusal on x86-64
q35/TCG and ARM64 virt/HVF QEMU using six isolated private images. New A/B and
installer templates seed STATE_SCHEMA=1; all eight boot-state image generators
were checked. Unknown versions stop before slot selection, passphrase input or
encrypted-root unlock. C3 remains partial: graphical health-confirmed boot after
rescue and final HD2 publication/read-back are open. Physical ARM64 pending. See
C3-schema-r1-results.txt and evidence/c3-r1/schema-r1/verified-results.json.
'''
milestones.write_text(t)
