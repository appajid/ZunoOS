# M8 hardware readiness assessment

13 November 2026. Status: waiting for physical target identification and access.
This document records verified static findings, not physical test results.

The accessible development host is a Mac Studio Mac14,13 with an Apple M2 Max,
32 GiB RAM and macOS/Darwin. Its macOS graphics, networking or audio behavior
cannot count as ZunoOS test results. No identified ZunoOS physical test endpoint
or external serial console was found in the project. The existing SSH entry is
for a different project and was not contacted. No disk was written and no machine
was rebooted or suspended during this assessment.

The x86-64 candidate is a user-reported Lenovo 3259T2Q, x64-based system,
Intel Core i3 family, 8 GiB RAM, Legacy BIOS and Windows 10. Lenovo identifies
Type 3259 as the ThinkPad Edge E530 family. The laptop is on the same Wi-Fi as
the Mac, and a spare USB drive is available. Its capacity, exact CPU, graphics,
network/audio controllers and remote-access endpoint remain uncollected. These
are inventory facts, not ZunoOS compatibility results. An identified ARM64
ZunoOS test target remains outstanding.

Reference: [Lenovo Type 3259 support](https://pcsupport.lenovo.com/in/en/products/laptops-and-netbooks/thinkpad-edge-laptops/thinkpad-edge-e530/3259/downloads/).

## Current verification matrix

| Gate | Physical x86-64 | Physical ARM64 |
| --- | --- | --- |
| Assigned model and access | ThinkPad Edge E530 / 3259T2Q candidate; access pending | Unassigned |
| Booting ZunoOS | Unverified | Unverified |
| Graphics and real input | Unverified | Unverified |
| Network transfer and reconnect | Unverified | Unverified |
| Audible playback / loopback | Unverified | Unverified |
| Suspend and resume | Unverified | Unverified |
| Physical memory / boot performance | Unmeasured | Unmeasured |

## Static findings verified in this repository

- The test harness directly supplies the kernel and initramfs to QEMU and uses
  root=/dev/vda. Existing artifacts are not a verified bootable USB/EFI image.
- The session unit waits for QEMU-specific keyboard/tablet aliases and card0.
  The input udev rules match QEMU USB device names.
- Weston selects Virtual-1 at 1024x768. The native shell rejects other desktop
  output dimensions and allocates a fixed-size background. Physical display
  discovery and bounded adaptive output handling need a separate hardware profile.
- The reviewed M6 package inventories lack the network/audio administration and
  EFI bootloader packages listed in evidence/m8-readiness/assessment.json.
  This is a package inventory finding, not proof that every possible kernel or
  library interface is absent. A complete tested network/audio path is unverified.
- No physical-device network transfer, audio observation or suspend/resume
  evidence exists. VM results remain valid only for their documented VM profiles.

No device-specific kernel/firmware package has been selected or installed, and
no untested hardware fix is claimed. The M6 desktop base and optional M7 profile
remain unchanged. M7's unmet Wine PSS target remains open separately.

## Next executable step

Collect the exact laptop CPU and controller IDs plus network/console access.
Then assign a physical ARM64 target. For each, establish a removable test-media
identifier and independent recovery/wake path before image writing or suspend.
See M8-design.md for the boot preparation sequence, five suspend/resume cycles,
peripheral acceptance gates and footprint measurement protocol. Physical test
results will be published only after ZunoOS runs on the named devices.
