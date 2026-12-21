"""Reconcile 1.3.16 R2 only. Historical observations do not grant admission."""
from f18_trial import *
from f18_vm import strict_fsck
import release_readiness as checker
from datetime import datetime
inv,assets=inputs()
review=completed('review','both')
fb=completed('feedback','both')
groups=read(review/'evidence.json')
need(sum(d['entries'] for d in groups.values())==322,'evidence volume')
for key,row in groups.items():
    p=evidence/key
    need(sha(p)==row['sha256'],'list changed')
    for line in p.read_text().splitlines():
        h,rel=line.split('  ',1)
        path=(p.parent/rel).resolve()
        need(path.is_relative_to(evidence) and sha(path)==h,rel)
host=read(review/'host-verification.json')
need(host['verified_artifacts']==8 and host['altered_index_refused'] and host['index_sha256']==ipin and host['cms_sha256']==cpin,'identity')
q=read(evidence/'execution.json')+read(evidence/'signed/execution.json')
for group in ('clean-install','automatic-rollback-retry'):
    q+=read(evidence/group/'execution.json')['accepted']
q.sort(key=lambda x:x['start'])
need(all(x['end']<=y['start'] for x,y in zip(q,q[1:])),'order')
need(all(x['samples'] and not x['collisions'] and x==read(evidence/x['task']/'serial.json') for x in q),'monitor')
excluded=[x['task'] for x in q if x['status']]
need(excluded==['boot-amd64-1','check-amd64-1'],'review exclusions')
clean=read(evidence/'clean-install/verification.json')
auto=read(evidence/'automatic-rollback-retry/verification.json')
need(clean['index']==auto['index_sha256']==ipin and clean['cms']==auto['cms_sha256']==cpin,'receipts')
summary={}
def ordered(t,markers):
    n=0
    for k in markers:
        need(k in t[n:],'missing '+k)
        n=t.index(k,n)+len(k)
def path(stage):return completed(stage,cpu)
def logfile(d):
    t=d.read_text(errors='replace').replace('\r','')
    need(not re.search('File system check failed|fsck exited|CONFIRM_RETRY|Kernel panic|Oops:|EXT4-fs error|I/O error|SQUASHFS error|oom-kill|worker query timed out',t),'anomaly '+str(d))
    return t
for cpu in arches:
    res=inv[cpu]['rescue']
    spec=inv[cpu]['update']
    guard=path('boot')
    boot=read(guard/'verified.json')
    need(boot['rescue']==res['sealed_installer_sha256']==assets[media(cpu)] and boot['console'] and boot['read_only'],'rescue')
    for log in [guard/'rescue.log',path('clean')/cpu/'prepare.log',path('clean')/cpu/'install.log',
                path('revert')/cpu/'operator/instrument.log',path('fallback')/cpu/'fixture.log',path('retry')/cpu/'clear-fault.log']:
        t=logfile(log)
        strict_fsck(t,'C2ROOT')
        ordered(t,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+cpu,'ZUNO_RESCUE#','reboot: Power down'])
    required={'damaged':'warning status=0','missing':'checker-unavailable status=127','incomplete':'incomplete status=1','status4':'checker status=4','status8':'checker status=8'}
    for name,reason in required.items():
        r=read(path('check')/(name+'.json'))
        p=path('check')/(name+'.log')
        t=logfile(p)
        need(r['test_only'] and r['trace']==sha(p) and r['parent']==boot['rescue'] and not r['console'] and r['poweroff'],'negative fixture')
        ordered(t,['ZUNO_RESCUE_FS REFUSED reason='+reason,'reboot: Power down'])
        need(not re.search(r'local-bottom|ZUNO_RESCUE_READY|ZUNO_RESCUE#',t),'unsafe rescue')
    c=clean['architectures'][cpu]
    i,u,b=c['install'],c['update'],c['rollback']
    a=auto['architectures'][cpu]
    f,r=a['failure_and_recovery'],a['retry']
    need(i['export_bytes']==9332326400 and i['pin']==res['signed_pin_sha256'] and i['rescue']==boot['rescue'],'provisioning')
    ordered(logfile(path('clean')/cpu/'install.log'),['RESCUE_PIN_VERIFIED arch='+cpu+' sha256='+i['pin'],'M12_INSTALL_COMPLETE arch='+cpu,'PROVISION_RC=0','BINDING_CREATED sha256='+u['binding'],'FULL_EXPORT_MATCH','STEP_RC=0','reboot: Power down'])
    roots={'A':u['initial_A'],'B':u['confirmed_B']}
    need(roots==dict(A=b['restored_A'],B=b['retained_B'])==f['original']==f['recovered']==r['roots'],'both partitions')
    need(roots['B']['prefix_sha256']==inv[cpu]['root_sha256'] and all(z['bytes']==2**30 for z in roots.values()),'root bytes')
    need(spec['manifest_sha256']==u['manifest']==f['manifest']==r['manifest'] and spec['bundle_sha256']==u['bundle']==r['bundle']==assets[update(cpu)],'update')
    ordered(logfile(path('revert')/cpu/'operator/control.log'),['HEALTHY slot=B version=1.3.16','GRUB_ORIGINAL_RESTORED','ORDER=A B','STEP_RC=0','reboot: Power down'])
    ordered(logfile(path('retry')/cpu/'clear-fault.log'),['ORDER=B A','GRUB_CONFIG_RESTORED_RECOVERED_ENV_PRESERVED','STEP_RC=0'])
    for stage,step,slots in [('picker','first-update','A'),('picker','first-update-B','B'),('revert','restored','A'),('fallback','fallback','BA'),('fallback','cold-boot','A'),('retry','retry','A'),('retry','retry-B','B')]:
        d=path(stage)/cpu/step
        t=logfile(d/'boot.log')
        need(''.join(re.findall(r'GRUB_SELECT slot=([AB])',t))==slots,'boot order')
        need(t.count('HEALTH_FAILED')==t.count('reboot: Restarting system')==int(slots=='BA'),'failure count')
        slot=slots[-1]
        ver={'A':'1.3.10','B':'1.3.16'}[slot]
        seq=['GRUB_SELECT slot=B','HEALTH_FAILED slot=B version=1.3.16 reboot_for_bootloader_fallback=1','reboot: Restarting system'] if slots=='BA' else []
        seq+=['GRUB_SELECT slot='+slot,'CONFIRM_MARKED slot='+slot,'HEALTHY slot='+slot+' version='+ver,'LOGIN_ACTIVE']
        if step in ('first-update','retry'):
            seq+=['ZUNO_UPDATE_UI SUBMITTED','INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb','ZUNO_TRUST VERIFIED manifest_sha256='+u['manifest']+' payload_verity=1','INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY']
        if stage=='fallback':
            seq+=['INSTALL_WORKER_BEGIN active=A bundle=bad.raucb','TRUST_REFUSED inactive_slot_untouched=1','ZUNO_UPDATE_UI REFUSED']
        ordered(t,seq+['reboot: Power down'])
        need(ver+' | slot '+slot in (d/'system.txt').read_text() and t.count('CONFIRM_MARKED slot=')==1,'desktop')
    summary[cpu]=dict(verified_roots=roots,negative_rescue_cases=required,gui_logins=7,signed_updates=2,operator_rollback=True,automatic_rollback=True,bad_bundle_refusals=2)
    print('Reconciled',cpu)
write(out/'audit.json',dict(package=host,manifests=groups,checks=summary,queue=q,excluded=excluded))
old=base/'f17-isolated-r1'
original=(old/'original/amd64/androidkeep-1/boot.log').read_text(errors='replace')
ordered(original,['CONFIRM_RETRY','exit status: 124','CONFIRM_RETRY','exit status: 124','HEALTH_FAILED slot=B version=1.3.16','HEALTHY slot=A version=1.3.10'])
for p in ('arm64/baseline-1','amd64/baseline-2'):
    ordered((old/p/'boot.log').read_text(errors='replace'),['CONFIRM_RETRY','exit status: 124','HEALTHY slot=B version=1.3.16'])
parent=authenticated()
need(read(package/'inventory/source-inventory.json')['prior_index_sha256']==pin,'R1 lineage')
prior={x['path']:x['sha256'] for x in parent['artifacts']}
need(all(assets[update(x)]==prior[update(x)] and assets[media(x)]!=prior[media(x)] for x in arches),'delta')
for p in [old/'Verified-results.md',old/'original/amd64/androidkeep-1/boot.log',old/'arm64/baseline-1/boot.log',old/'amd64/baseline-2/boot.log',old/'original/amd64/prepare.log']:
    lines=(old/'Evidence-SHA256SUMS').read_text()
    need(sha(p)+'  '+str(p.relative_to(old)) in lines,'prior record '+str(p))
tests=subprocess.run([sys.executable,'-B','-m','unittest','-v','test_release_readiness','test_f17_check_log'],cwd=scripts,capture_output=True,text=True)
write(out/'test-results.txt',tests.stdout+tests.stderr)
need(tests.returncode==0 and '\nOK' in tests.stderr,'regressions')
print(tests.stderr.splitlines()[-3:])
gates=[
('baseline','bounded','Both clean installations booted A and confirmed B after the initial update and the retry.','Run five consecutive cold boots per architecture with first input, persistent file access and clean shutdown.'),
('accounts-session','bounded','Encrypted provisioning, graphical logins and orderly shutdowns are recorded.','Repeat lock before sleep, wake, invalid or stale session refusal, logout and crash cleanup using the frozen candidate.'),
('trust-updates','bounded','Signed index, guest tamper refusal, four signed installations via picker and four malformed bundle refusals.','Reconcile wrong signer, wrong CPU, altered bundle, clock and revocation controls with the shipping keys, update policy and hardware boot chain.'),
('install-recovery','bounded','Blank install, recovery binding, both rollback modes, retry and five rescue refusal scenarios per CPU.','Test interrupted update and writable-state migration. Prove encrypted recovery, wrong-passphrase refusal, Personal restore and user file persistence on this pair.'),
('desktop-accessibility','bounded','System identity, picker and login work. Files, scaling, input languages, hotplug and memory tests predate the revised rescue.','Complete keyboard-only navigation, accessibility and private diagnostic permissions. Repeat the affected Files and rescue-backed data checks.'),
('resources-reliability','failed','Open inherited defects on the same desktop lineage. No unexpected failure in the R2 logs checked here.','Resolve the unplanned slot fallback and earlier x86-64 panic. Repeat matched load trials, extended soak, power cycles and resource checks.'),
('compatibility-scope','bounded','R2 omits optional packs. Prior app observations used other disk lineages.','Qualify native Mousepad, Android Notepad and Windows 7-Zip with signed pack delivery on the advertised targets. Include launcher, save, restart, upgrade, rollback, uninstall, reinstall and both data choices.'),
('supply-chain','bounded','Eight signed files match. The detached public CMS is held separately.','Document reproducibility, inventory and provenance, license and source obligations, redistribution, vulnerability owners, key exclusion and signed optional-pack delivery.'),
('operator-guidance','bounded','VM scope and rescue reference are indexed.','Rehearse the exact tester handoff with the separate signature, checksums, support limits, recovery and redacted issue reporting.'),
('physical-amd64','pending','Earlier ThinkPad observations do not qualify this candidate.','Use a hardware-specific build for ThinkPad 3259T2Q installation and recovery, graphics, input, Wi-Fi, audio, suspend and persistence. Ethernet remains unclaimed.'),
('alpha-feedback','pending','Independent evidence has not been verified. Availability remains unknown.','Review representative use and repeated upgrade and recovery reports, triage severity, retest and close blockers.'),
('physical-arm64','pending','Virtual-only ARM64 by owner request.','Defer hardware work. Required for dual-hardware Beta only.')]
candidate_id=candidate+'@sha256:'+ipin
rows=[dict(id=k,status=s,reviewed=v,remaining=n) for k,s,v,n in gates]
for track,cpus in checker.TRACKS.items():
    data=dict(schema=1,candidate_id=candidate_id,track=track,architectures=sorted(cpus),gates=rows)
    decision=checker.evaluate(data,out,track,candidate_id)
    need(decision['admission']=='blocked' and {r['gate'] for r in decision['blockers']}==checker.required(track),'admission')
    write(out/(track+'-checklist.json'),data)
    write(out/(track+'-decision.json'),decision)
    print(track,len(decision['blockers']),decision['admission'])
