# ZunoOS · Working guide

Read `docs/Roadmap.md` and `docs/Architecture.md` first. They are the plan and the structure. This file is how to work.

## What ships today

The desktop is being rebuilt to the structure in `docs/Architecture.md`. Until then:

| Program | Source |
|---|---|
| Desktop shell, Settings, picker, accessibility | `hardware-native/` |
| Desktop controls service | `controls/` |
| Platform service | `platform/` |
| App lifecycle runtime | `desktop-runtime/` |
| Windows app helper | `compatibility/` |
| Login, lock, sleep guard | `auth/` |
| Compositor plugins | `compositor/` |
| Update verifier | `trust/` |
| Updater | `updater/` |
| Boot checker | `bootcheck/` |
| Installer, rescue, provisioning | `installer/`, `rescue/`, `provisioning/` |
| Wi-Fi recovery | `wifi-recovery/` |
| Configuration and assets | `config/`, `assets/` |

## Rules

These rules replace section 8 of the November plan where they differ.


1. **Edit in place.** Never copy a source folder to make a new revision. Git keeps history.
2. **Commit after each finished change** with a plain message.
3. **Versions.** Development builds are `1.4.0-dev.N` and are never signed. Ask the owner before creating a release candidate or asking for a signature. Do not invent revision suffixes such as R7 or r2.
4. **Testing.** Unit tests for every change. Run `tests/r6/` once per release candidate, not once per fix. Record results on one page per candidate. Do not keep failed pilots unless they show a real defect.
5. **Speed.** Measure only on accelerated VMs: KVM for x86-64, HVF for ARM64.
6. **Scope.** Work on the current roadmap phase. Write a one-line note for anything else and move on.

## Safety

- Never write an image to a USB drive or physical disk.
- Private keys, passwords, LUKS headers and recovery credentials never enter the repository, logs or reports. `config/*.local.json` is ignored.
- Large build output lives on Macintosh HD2 under `ZunoOS/build`, reached through the `build` link. Do not delete anything there without the owner's approval.
- Only the owner runs signing and enrollment, offline.
