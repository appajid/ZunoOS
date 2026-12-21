# ZunoOS Roadmap

**Version 2 · 22 December 2026.** Replaces the 110-item competitive roadmap of 18 December, which stays in Git history under the tag `before-compact`.

## Goal

A compact desktop operating system for x86-64 and ARM64 that runs Linux, Windows and Android apps smoothly and quickly.

## Rules

1. **One build.** One script builds each system from a pinned Debian snapshot. No system is made by patching the previous one.
2. **Few versions.** Development builds are `1.4.0-dev.N`, unsigned and never handed out. Only a release candidate is signed. Fixes are collected into the next candidate, not issued one at a time.
3. **Test what users do.** Each candidate gets one run of the regression suite in `tests/r6/` and one hands-on session per architecture. Results go on one page per candidate.
4. **Measure speed with real acceleration.** Use KVM on x86-64 and HVF on Apple Silicon. Emulated x86-64 timings are not performance results.
5. **Keep the base small.** Wine, FEX and Android stay optional packs that cost nothing until used.

## Phase 1 · Clean base (now)

- [ ] Single build script for both architectures: root image, initramfs with the boot checker, installer and rescue media.
- [ ] Keep R6: per-slot signed boot records, the R6 updater, rescue record repair.
- [ ] Owner: run the R6 key enrollment. Do not sign R5.
- [ ] Regression suite passes on the new build: install, four-version update chain, fault cases, desktop update.

## Phase 2 · Apps, smooth and fast

One **Apps** page lists only apps whose pack is present. Each app installs, opens, saves, survives an update and removes cleanly.

| Family | Runtime | First apps | Proposed target on an accelerated VM |
|---|---|---|---|
| Linux | Native packs | Mousepad, Gnumeric, Drawing | Open in under 2 s |
| Windows | Wine, plus FEX on ARM64 | 7-Zip, Notepad++ | Open in under 5 s after first start |
| Android | Android runtime pack | Notepad | First open under 20 s, later under 5 s |

- [ ] One shared Windows runtime pack, one prefix per app.
- [ ] Android: fix the ARM64 sidebar issue and measure launch with HVF and KVM.
- [ ] Idle desktop at or below 250 MiB with no app running.

## Phase 3 · Desktop polish

- [ ] Apps page: hide missing apps, remove AbiWord, fix overlapping labels.
- [ ] Dialogs fit a 1024 × 768 screen.
- [ ] Files, Settings, update page and recovery read clearly to a new user.

## Phase 4 · Closed Beta (x86-64)

- [ ] One signed candidate built by the single build script.
- [ ] Lenovo ThinkPad 3259T2Q: install, update, rollback, Wi-Fi, audio, suspend.
- [ ] Five to ten testers for two weeks. Fix blockers, then release.
- [ ] Owner decisions: licence, independent reviewer.

ARM64 stays virtual-only until a physical board is chosen.

## After Beta

App store, Flatpak, Secure Boot, TPM, gaming, multi-monitor, phone layout, cross-device features, macOS research and the optional Windows VM. These are deliberately deferred.

## Open issues carried over

- CORE-01 kernel panic: probably an emulator race. Close with a KVM run. See [analysis](CORE-01-int3-Panic.md).
- The shipped 1.3.19 shell source is not in Git. Version 1.4.0 uses the Git source.
