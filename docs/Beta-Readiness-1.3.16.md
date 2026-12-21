# ZunoOS 1.3.16 · Beta readiness review

**13 December 2026 | Hold closed Beta. Continue isolated QEMU testing.**

[Managed Alpha v1.3.16-managed-alpha.1](https://github.com/appajid/ZunoOS/releases/tag/v1.3.16-managed-alpha.1) is a public test release for disposable, offline VMs. Its installer creates 1.3.10 on slot A. The matching signed update installs 1.3.16 on B. Do not write these images to a physical disk. The optional Wine and Android packs and third-party apps used in the lab are separate.

**Next action** — Freeze an inventory for this exact installer and update pair, prepare its release index for offline signing, then verify the returned CMS and refusal of a deliberately altered index on both QEMU architectures. Follow with the complete blank-workspace rehearsal. Preserve the existing Alpha release. A change to a signed payload requires a new candidate and a review of which evidence still applies.

## Admission decision

| Track | Decision and scope |
|---|---|
| Integrated QEMU Alpha | Hold formal admission. Each of the nine shared requirements has partial evidence. The limited public Alpha can still collect VM feedback. |
| Closed x86-64 Beta | Hold. The nine shared requirements plus physical x86-64 qualification and representative Alpha feedback remain open. |
| Dual-hardware Beta | Hold. Physical ARM64 is an additional requirement. Keep ARM64 virtual-only and physical testing pending. |

These are coverage judgments for one candidate. They do not count failed tests, measure percentage complete or predict a ship date. The project checker evaluates the supplied judgments and proof bindings. An independent release review remains necessary.

## Evidence rechecked

| Area | Verified result | Boundary |
|---|---|---|
| Public release | All six GitHub-reported names, sizes and SHA-256 digests matched local files. Both compressed installers streamed to the expected raw image digests. The CMS in each update matched its enrolled signature and reviewed manifest. | The installer identity is inherited from the signed 1.3.14 package. The 1.3.16 checksum list has no separate release-index signature. |
| First update | Both installers authenticated their templates. Saved clean 1.3.10 desktops used the picker and reached healthy 1.3.16 B with the expected payload hashes. | No new disk was provisioned in this rehearsal. |
| Rollback and retry | On both architectures, 1.3.15 A updated to 1.3.16 B. Operator rollback restored A. A separate injected session failure caused one automatic restart to A. After removal of that test fault, the picker retried successfully and B booted twice. Root hashes and Notepad records matched. | These tests used the 1.3.15 fallback. They do not prove the initial 1.3.10 fallback path. |
| Android | Fourteen ordinary signed desktop boots passed. Each architecture completed three independent cold launches and two fresh install and cold-reopen pairs. The original notes and saved rows persisted. | One supplemental tutorial test stopped after an OCR miss. The corrected harness passed. ARM64 sometimes showed an empty sidebar after saving. Back refreshed it and the selected note was intact. |
| Kernel load | Three x86-64 trials, four vCPUs and 4 GiB. Across 1,273.07 guest seconds there were 442 successful comparisons covering 884 MiB of writes. All 21 complete minutes showed I/O and memory reclaim. No panic, Oops or OOM kill. A separate cold boot reopened the note. All four SQLite and B hash checks passed. | Observed cold launch took 260.453 guest seconds to the launch marker. Pointer input lagged. These runs do not resolve the earlier panic or provide a controlled launch benchmark. |

The original x86-64 failure occurred during the 1.3.15 pre-signing install, before Android readiness. The first int3 mapped to a scheduler wakeup during page-read completion. The kernel did not change. The interleaved trace does not independently locate a second fault. The separate instrumented install found neither monitored scheduler event enabled in 1,529 samples. Transient activity remains possible. Keep this release blocker open.

## Work to close before B1

1. **Trust, packaging and distribution.** Complete the signed index and negative checks on both architectures. Reconcile signer, payload, clock, revocation and architecture refusals for the candidate. Record source and dependency inventories, reproducibility, patch ownership, signing and redistribution evidence for the OS and any optional packs. Define the hardware boot trust scope.
2. **Fresh installation and recovery.** On each VM use a new blank workspace, provision encrypted storage, create the user, apply the first update through the picker and verify B. Test failed first B boot back to 1.3.10 A, retry, interrupted update, recovery-key unlock, offline restore and saved-data integrity. Record data-space headroom. Exercise the actual tester instructions end to end.
3. **Desktop, session and resources.** Bind first input and native persistence, authorization refusals, logout and crash cleanup, lock and wake, Files and Trash, accessibility, 1× and 2× scaling, multilingual input, hotplug, diagnostics, repeated boots and low-memory workloads to this candidate. Compare idle RAM, response and launch time under equivalent profiles. Investigate delayed input and the ARM sidebar. Resolve the kernel issue with evidence and independent defect review before promotion.
4. **Applications.** Run the full guided lifecycle on a fresh installation with a supported delivery path for optional packs. Cover Mousepad and Android Notepad on both virtual targets and 7-Zip through Wine on x86-64. Check icon publication and removal, meaningful use, save, cold reopen, updates, rollback, uninstall, reinstall and both data choices. Document ABI and runtime limits. A dual Beta also needs Windows evidence for ARM64. Keep GenOffice deferred and AbiWord excluded. There is no general Windows, Proton or mobile compatibility claim.
5. **Hardware, testers and final review.** Build and qualify a hardware-specific x86 image on the Lenovo ThinkPad 3259T2Q. Cover install, recovery, graphics, input, Wi-Fi, audio, suspend and persistence. Keep Ethernet unclaimed until tested. Collect representative Alpha use and repeat upgrade and recovery results, triage by severity, close blockers, freeze supported features, finish recovery and private reporting guidance, then rerun admission. No public GitHub issues were returned in this review. That supplies no evidence of representative use.

## Audit trail

This was a review of retained QEMU records, screenshots, signed manifests and release files. No new VM or hardware boot was performed, no signing keys were used and no release was changed. The live GitHub API supplied asset metadata. Local copies supplied the bytes for hashing. The download inventory SHA-256 is `312e0601b9cdd7f8f7d3eda108f2d87a42643005ade6870a16bf82bf3c00c673`.

The seven pinned 1.3.16 manifests covered 768 entries, including 178 pre-signing entries. The remaining 590 cover signed tests, tester media, rollback, retry, startup and kernel load. The 17 earlier 1.3.14 manifests covered 996 entries checked against their saved lists. Earlier results include blank provisioning, desktop, account, recovery and app workflows. They remain historical. The 13 host-side admission tests passed.

The HD2 review folder contains release-assets.json, receipts.json, verified-observations.json, the checker test log, and a checklist and admission decision per track. Source evidence is under ZunoOS/build/android-installer-1316-r1. The repository references are docs/Release-Readiness-Checklist.txt and scripts/release_readiness.py. To repeat the checks, run scripts/review-beta-1316.py with Python 3.14 in the order assets, receipts, review. The assets phase reads live release metadata. The other phases read local evidence and all phases update only their review outputs.
