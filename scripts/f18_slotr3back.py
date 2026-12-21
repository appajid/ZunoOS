"""Fail the first signed B session in a disposable child with unchanged GRUB counters."""
from core06_r3_recovery import *
from r3_fallback_log import validate_fallback
before=read_roots(original)
share=folder/'picker-folder'
share.mkdir()
shutil.copyfile(bundle_path,share/bundle_path.name)
need(sha(share/bundle_path.name)==assets[update(arch)],'picker input')
(share/'bad.raucb').write_bytes(b'Invalid ZunoOS rehearsal bundle\n')
fault=folder/'trial.qcow2'
trial['arm_trial'](arch,original,fault,logs,rescue)
fixture=rescue_boot('fixture.log','SIGNED_B_TRIAL_SESSION_FAULT_ARMED')
need(all(m in fixture for m in ('ORDER=B A','B_TRY=0','B_OK=1')),'B trial state')
print(arch,'B-only session fault injected with unchanged boot environment')
for label,parent,failed in [('fallback','trial',version),('cold-boot','fallback',None)]:
    trial['picker']['run'](arch,'restored',location=(work,out),parent_name=parent,label=label,failed_trial=failed,signed_bundle=bundle_path)
    d=logs/label
    t=(d/'boot.log').read_text(errors='replace')
    need(t.count('HEALTH_FAILED')==int(bool(failed)) and 'version=1.3.10 slot=A' in t and
         '1.3.10 | slot A' in (d/'system.txt').read_text() and t.count('ZUNO_UPDATE_UI SUBMITTED')==1,'recovered desktop')
    need(not re.search('Kernel panic|Oops:|I/O error|File system check failed|fsck exited|EXT4-fs error|SQUASHFS error|oom-kill|worker query timed out',t),'boot anomaly')
    print(arch,label,'A desktop login, review, cancellation and malformed update refusal')
trial['audit_boot_logs'](logs,trial_version=version)
cold=folder/'cold-boot.qcow2'
final=files_boot(cold,'files-A','A','1.3.10')
chain=audit(final,[cold,folder/'fallback.qcow2',fault])
after=read_roots(final)
need(before==after,'root partitions changed')
for label in ('fallback','cold-boot','files-A'):
    path=logs/label/'boot.log'
    t=validate_fallback(path.read_text(errors='replace')) if label=='fallback' else trace(path,
        ['GRUB_SELECT slot=A','CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','reboot: Power down'])
    need('CONFIRM_MARKED slot=B' not in t and 'HEALTHY slot=B' not in t,'B incorrectly accepted')
    if label=='fallback':
        need(t.index('HEALTH_FAILED slot=B')<t.index('LOGIN_ACTIVE'),'login before rollback')
digests={str(f.relative_to(logs)):sha(f) for f in sorted(logs.rglob('*')) if f.is_file()}
finish(logs=digests,source_stamps=source_stamps,reviewed=accepted['audit'],parent=prev.name,binding=proof['binding'],manifest=manifest,bundle=assets[bundle],chain=chain,staged_stamp=origstamp,
       original=before,recovered=after,disk=stamp(final),notes=proof['notes'],picker_refusals=2,
       boots=['B failed 1.3.19','A healthy 1.3.10','A cold 1.3.10','A Files 1.3.10'])
print('PASS',arch,'automatic B to A, picker refusal, saved notes and both root hashes')
