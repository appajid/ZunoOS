"""Record scoped readiness without porting an ARM-only update to the paired release."""
import release_readiness as rr
import json
def assess(path,sha,save):
    candidate='1.3.16-managed-alpha.1-index@sha256:'+sha
    gates={
        'baseline':('B boot, account login and native persistence on both signed guests','Complete the repeated first-input and complete cold-start matrix.'),
        'accounts-session':('Lock, invalid login and unlock refusal, logout and login again','Repeat crash cleanup, suspend and wake and the authorization matrix.'),
        'trust-updates':('Enrolled signed index accepted and a changed index refused. First signed update, rollback and retry covered.','Reconcile all signer, payload, clock, revocation and architecture refusals for the candidate.'),
        'install-recovery':('Blank install of 1.3.10 A, picker update to 1.3.16 B, automatic A recovery and successful retry on each CPU.','Close interrupted update, encrypted data recovery and rescue warning handling.'),
        'desktop-accessibility':('Files and Trash, scaling and focus, six input languages and hotplug','Complete current accessibility and private diagnostic export checks.'),
        'resources-reliability':('448 and 1024 MiB file tests and sustained pressure. A 1.3.16 guest timed out during RAUC confirmation under concurrent host load.','Close the unexpected fallback and the earlier 1.3.15 kernel panic. Repeat under a controlled workload.'),
        'compatibility-scope':('Optional lab runtimes on 1.3.16 and separate ARM64 Windows work through 1.3.18.','Select one signed installer and update pair and qualify all advertised workflows including removal and recovery on that pair.'),
        'supply-chain':('Release index and separate test component digests retained.','Verify optional pack provenance and delivery, component inventory, source availability, redistribution review and release procedures.'),
        'operator-guidance':('Existing VM-only tester and recovery documents','Rehearse the frozen tester instructions, recovery, privacy and reporting.'),
        'physical-amd64':('Historical ThinkPad live tests only','Hardware-specific candidate and separately authorized physical testing required.'),
        'physical-arm64':('QEMU only','Physical ARM64 deferred by owner.'),
        'alpha-feedback':('Availability unknown. No representative reports identified within this search.','Review existing independent results when located, triage and verify fixes.')}
    for track,arches in rr.TRACKS.items():
        rows=[]
        for gate,(reviewed,remaining) in gates.items():
            status='pending' if gate.startswith('physical-') or gate=='alpha-feedback' else 'failed' if gate=='resources-reliability' else 'bounded'
            rows.append(dict(id=gate,status=status,reviewed=reviewed,remaining=remaining))
        c=dict(candidate_id=candidate,schema=1,track=track,architectures=sorted(arches),gates=rows)
        decision=rr.evaluate(c,path,track,candidate)
        if decision['admission']!='blocked' or decision['production_approval']:raise ValueError('Incorrect admission')
        save(path/(track+'-checklist.json'),c)
        save(path/(track+'-decision.json'),decision)
