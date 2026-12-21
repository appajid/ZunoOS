"""Archive a dated review without modifying prior evidence or the signed package."""
from f18_trial import *
import datetime
decision,review,feedback,names=[completed(name,'both') for name in ['decision','review','feedback','names']]
jobs=[review,feedback,names,decision]
ledger=[read(d/'serial.json') for d in jobs]
need(all(a['end']<=b['start'] for a,b in zip(ledger,ledger[1:])),'review overlap')
audit=read(decision/'audit.json')
need(audit['package']['index_sha256']==ipin and audit['package']['cms_sha256']==cpin,'package')
need('Ran 24 tests' in (decision/'test-results.txt').read_text(),'checker tests')
dest=evidence/'beta-review-2026-12-18'
dest.mkdir()
copy=dest/'source'
copy.mkdir()
for script in ('f18_review','f18_feedback','f18_names','f18_decision','f18_consolidate','f18_trial','f18_common','f18_receipt','f18_vm','f18_queue','release_readiness','test_release_readiness','test_f17_check_log','f17_check_log'):
    shutil.copyfile(scripts/(script+'.py'),copy/(script+'.py'))
for src in [decision,review]:
    for p in src.iterdir():
        if p.is_file() and p.name not in ('serial.json','console.log','verification.json'):
            shutil.copyfile(p,dest/p.name)
write(dest/'review-execution.json',ledger)
d=read(dest/'dual-beta-checklist.json')
need(d['candidate_id']==candidate+'@sha256:'+ipin,'candidate')
table='\n'.join('| '+g['id']+' | '+g['status']+' | '+g['reviewed']+' | '+g['remaining']+' |' for g in d['gates'])
for key,number in [('qemu-alpha',9),('x86-beta',11),('dual-beta',12)]:
    result=read(dest/(key+'-decision.json'))
    need(result['admission']=='blocked' and len(result['blockers'])==number,key)
batch=[]
for folder in [feedback,names]:
    for p in sorted(folder.glob('?.json')):
        doc=read(p)
        paths=doc.pop('paths',doc.pop('candidates',[]))
        doc.update(matches=len(paths),search=folder.name,record_sha256=sha(p))
        batch.append(doc)
write(dest/'feedback-coverage.json',dict(as_of='2026-12-18 IST',availability='unknown',independent_submissions_verified=0,
    repository='appajid/ZunoOS',queries=['repo:appajid/ZunoOS is:issue','repo:appajid/ZunoOS is:pr'],issues_returned=0,
    prs_returned=0,discussions_enabled=False,default_branch_search={'feedback':[],'tester':['README.md'],'report':['README.md']},local_metadata=batch))
summary="""# ZunoOS 1.3.16 revision 2 · Beta readiness
18 December 2026 IST · Private engineering review

**Hold closed Beta.** Keep the signed Managed Alpha pair in private QEMU testing. The rescue and update sequence is verified for the tested cases. Two inherited reliability issues and incomplete qualification still prevent promotion. No release, deployment or hardware changes were made.

| Track | Admission decision | Open requirements |
|---|---|---|
| [Internal QEMU Alpha](qemu-alpha-decision.json) | Hold formal admission | 9 shared |
| [Closed x86-64 Beta](x86-beta-decision.json) | Hold | 9 shared, current x86-64 hardware and independent Alpha feedback |
| [Dual-hardware Beta](dual-beta-decision.json) | Hold | Same 11 plus physical ARM64 |

The nine shared categories include eight with partial evidence and one reliability hold. These counts describe checklist categories, not a count of product bugs or a completion percentage. Physical ARM64 remains pending and does not block an x86-only Beta.

## Verified on this revision

The review revalidated the owner's detached CMS against public enrollment and hashed all eight indexed files on Seagate, totaling 8,350,534,214 bytes. A copy with one newline added failed CMS content verification. Both retained QEMU receipts match that outcome. The CMS remains separate on HD2. [Host results](host-verification.json) · [Guest signature tests](../signed/Signed-index-results.md)

| Reviewed QEMU evidence | x86-64 BIOS | ARM64 UEFI |
|---|---|---|
| Read-only rescue check before prompt | Five passes | Five passes |
| Damaged metadata, absent checker, incomplete check and errors 4 and 8 | 5/5 refused | 5/5 refused |
| New encrypted installation, binding and complete 9,332,326,400-byte export comparison | Passed | Passed |
| 1.3.10 A to signed 1.3.16 B through the desktop picker | Confirmed B | Confirmed B |
| Operator rollback from confirmed B | Healthy A | Healthy A |
| First B session deliberately blocked on a separate copy | One restart to A | One restart to A |
| Next cold boot and malformed update refusal | Healthy A, refused | Healthy A, refused |
| Signed retry after removing the injected fault | Confirmed B | Confirmed B |
| A and B root partition hashes across both recovery paths and retry | Matched | Matched |

[Rebuilt rescue and fault tests](../Verified-results.md) · [Clean install and operator rollback](../clean-install/Verified-results.md) · [Automatic recovery and retry](../automatic-rollback-retry/Verified-results.md)

The original read-only rescue attempted repair, exited 8 and continued to the console. That earlier check remains failed. R2 stopped on incomplete or suspect results, including a real filesystem inconsistency that returned zero. Negative tests used disposable children. Both rebuilt rescue hashes changed. Both updates match the earlier signed payloads. The older references and the saved-data checks affected by the warning retain their original limits. Matching system roots alone cannot establish the integrity of Personal files.

## First priorities

1. **Resolve the unplanned rollback.** The [earlier x86-64 log](../../f17-isolated-r1/original/amd64/androidkeep-1/boot.log) records two busctl status-124 timeouts, failed B health and a fallback to A. Host activity overlapped that run, so the cause is unresolved. Isolated stock boots also needed one confirmation retry on [x86-64](../../f17-isolated-r1/amd64/baseline-2/boot.log) and [ARM64](../../f17-isolated-r1/arm64/baseline-1/boot.log). No unexpected retry appeared in the 14 reviewed R2 graphical boot logs. Repeat matched, serialized trials under controlled load, recording first frame, RAUC activation, confirmation deadline and result. Keep early service startup experimental.
2. **Resolve the earlier x86-64 panic.** The 1.3.15 pre-signing failure remains open on the inherited kernel. [Later load tests](../../android-installer-1316-r1/kernel-load-1316-r1/Verified-results.txt) did not reproduce it. Preserve the trace, test a reproducible workload and obtain independent defect review.
3. **Prove data recovery using the corrected rescue.** Exercise wrong-passphrase refusal, recovery-key unlock, offline Personal restore, interrupted updates and state migration. Verify file hashes and desktop reopening after cold boot. Complete session, suspend, accessibility, diagnostic privacy and resource regression on the same frozen pair.
4. **Freeze supported software and qualify delivery.** Prior Windows and Android results cover separate lab configurations. ARM64 FEX and Wine on 1.3.18 cannot qualify the paired 1.3.16 release. Repeat the supported app lifecycle and finalize supply-chain and operator checks. [Prior app evidence and limitations](../../f17-isolated-r1/Verified-results.md)
5. **Require hardware and tester evidence before B1.** Use a separately approved hardware-specific build for the ThinkPad. This QEMU installer is VM-only. Collect independent longitudinal feedback, resolve release-blocking defects and repeat admission.

## Independent Alpha feedback

**Open. Availability unknown.** No independent submission was verified. [GitHub issues](https://github.com/appajid/ZunoOS/issues?q=is%3Aissue) and [pull requests](https://github.com/appajid/ZunoOS/pulls?q=is%3Apr) returned no entries. Discussions was disabled. Searches for feedback, tester and report yielded only [tester instructions](https://github.com/appajid/ZunoOS/blob/ea3f98c727c06ae6d392fafbc3020579e02c5228/README.md).

Read-only directory and filename searches covered LaCie 4TB, the project and HD2, plus selected Seagate, Downloads and Desktop locations. The first LaCie pass covered 20,747 directories and 135,501 filenames. A second overlapping pass considered generic Alpha and Beta names. The counts are not additive. Local matches included guides, automated rehearsals and diagnostic-export test artifacts. Owner observations and internal tests cannot establish independent use. Private channels, excluded paths, nonstandard names, archives and material elsewhere remain possible. Unrelated contents were not opened. [Search scope](feedback-coverage.json)

For each available report, record a pseudonymous tester identifier, release tag and revision, CPU, VM or device profile, duration, steps, expected and observed results, upgrade and recovery history, severity and retest outcome. Request redacted evidence only. No outreach was performed.

## Checklist and audit trail

"""+'| Requirement | Status | Evidence and limits | Remaining work |\n|---|---|---|---|\n'+table+"""

The review used the project checklist and admission checker. All 24 admission and log-handling regression tests passed. All 322 entries across four retained evidence lists matched. The two excluded early x86-64 harness attempts remain recorded in the ledger. This was a host recheck and examination of previous QEMU logs, not a new VM or hardware run. No private signing material was needed.

[Reconciled audit](audit.json) · [Evidence lists](evidence.json) · [Checker tests](test-results.txt) · [Review queue](review-execution.json) · [Review checksums](SHA256SUMS)
"""
write(dest/'Beta-readiness.md',summary)
for name in re.findall(r'\]\(([^)]+)\)',summary):
    if not name.startswith('https:') and name!='SHA256SUMS':need((dest/name).is_file(),name)
paths=sorted(p for p in dest.rglob('*') if p.is_file())
write(dest/'SHA256SUMS',''.join(sha(p)+'  '+str(p.relative_to(dest))+'\n' for p in paths))
for line in (dest/'SHA256SUMS').read_text().splitlines():
    h,n=line.split('  ',1)
    need(sha(dest/n)==h,n)
print('Review archived',dest,len(paths),'checksums verified')
