# M8 physical hardware status

14 November 2026. **Partially verified on x86-64; M8 remains incomplete.**

The physical target is the Lenovo ThinkPad Edge E530 / 3259T2Q, i3-2328M,
8 GiB RAM, Intel HD Graphics 3000, Intel Wireless-N 2230 and Conexant CX20590
analog audio. It boots the experimental SanDisk USB via Legacy BIOS. The Mac
Studio is the development host, not a physical ARM64 ZunoOS test result.

## Current verification matrix

| Gate | ThinkPad x86-64 | Physical ARM64 |
| --- | --- | --- |
| Display/input | i915 LVDS 1366x768, software rendering; user-observed pointer/display; Settings Fn+F10 maximize/restore, including after wake | Unassigned; unverified |
| Wi-Fi | Interface-bound digest/DNS/reconnect; five physical S3/Wi-Fi cycles verified | Unverified |
| Ethernet | Untested; no cable available. Not a failure. Wi-Fi satisfies the tested networking path | Unverified |
| Audio output | Identified analog device; audible stereo before and after wake, saved user yes and completed test signal | Unverified |
| Audio capture | Unverified; not inferred from playback | Unverified |
| Suspend | Five kernel-proven connected S3/Wi-Fi cycles, plus a separate post-wake display/input/audio check | Unverified |
| File workflow | Create, custom text, rename and actual Trash persistence verified on USB after reboot | Unverified |
| Measurements | Three supervised cold-boot logs, nine settled RAM samples, selected process PSS and CPU intervals verified | Unmeasured |
| Boot reliability | One user-reported missed detection across all testing; same-port reseat restored it. Current metadata/reads pass; cause unproven | Unverified |

The latest audio command records -30 dB although the user reported level 2,
normally -20 dB. Preserve this discrepancy; accept observed stereo audibility,
not a specific -20 dB setting for that session. Function-row mapping is known:
plain F10 emits a media key; Fn+F10 delivers F10 and maximizes Settings.

First desktop frame over the three-boot cohort: 11.00–11.24 seconds after kernel
start (median 11.055), excluding firmware/bootloader. Median MemTotal minus
MemAvailable over nine samples: 348.27 MiB. Selected four-process PSS totals:
30.97–34.95 MiB; these are not total OS PSS. Do not infer blanket resource-budget
compliance, unattended boot reliability or performance on other machines.

No observation after one wake is silently applied to every prior network cycle.
GPU acceleration, display hotplug/multiple displays, audio capture/calibration
and broad Windows compatibility remain outside these physical pass claims.
M7's unmet aggregate Wine PSS target remains open separately.

## Evidence and remaining scope

- Earlier Wi-Fi setup investigation and fix: ThinkPad-Round5-Findings.txt.
- Five sleep/Wi-Fi cycles: ThinkPad-Round6-Findings.txt.
- File/Trash and three cold boots: ThinkPad-Round8-Findings.txt.
- Post-wake display/input/audio: ThinkPad-Round9-Findings.txt and
  evidence/m8-thinkpad-round9/assessment.json.
- Full hardware protocol: M8-design.md. Preview software scope:
  Desktop-Preview-Verification.txt.

The user clarified that missed USB detection occurred only once across all tests.
Retain it as an isolated observation with an unproven cause; monitor for recurrence
without requiring repeats of completed tests. Physical ARM64 stays
pending because no device is available; continue current ARM64 QEMU checks. Ethernet stays explicitly untested until a cable is available; the
network protocol permits Ethernet or Wi-Fi evidence. No full M8 acceptance or
desktop release date is claimed. No USB rewrite was needed for this review.

USB investigation: the issued boot header matches, ten sampled-read passes
and non-repairing FAT checks pass. No USB rewrite/repair was applied. Mac
absence immediately after prior safe eject is expected and is not independent
evidence of a Mac detection fault. The ThinkPad cause remains unproven; see
USB-Detection-Investigation.txt. Current ARM64 QEMU desktop checks (17), unit
tests (5 recovery/setup + 2 controls), socket checks (8) and independent saved
result audit pass. These remain virtual results, not physical ARM64 acceptance.
