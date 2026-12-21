# M8 physical hardware verification

Status: partial x86-64 physical verification; see M8-readiness.md and round 3
findings. The ARM64 physical target remains unassigned. The ARM64 development
host runs macOS, not ZunoOS.
QEMU evidence from M0–M7 remains virtual-device evidence only.

## Required targets and boot preparation

Identify one physical x86-64 machine and one physical ARM64 machine, including
model, SoC/CPU, RAM, GPU/display, storage, network and audio controllers, firmware
and boot method. Obtain a console or out-of-band recovery route, the access
endpoint and the removable test storage identifier. A VM, cloud VM or a machine
running another OS cannot certify ZunoOS hardware behavior.

Create a device-specific bootable removable image after target identification.
The existing files are a standalone ext4 root, kernel and initramfs for direct
QEMU boot, not a universal bootable USB image. Select the target bootloader,
partition scheme, root UUID, device tree/ACPI path, kernel and required firmware
from actual device evidence. Retain package/source hashes and licensing records.
Keep the small M6 desktop base; the M7 Wine payload stays optional.

Writing removable media requires an exact verified device identifier. Do not
infer a disk from enumeration order. Internal storage is outside the test-image
write scope. Do not reboot the development/control host as a substitute for a
separate target. Read-only target discovery can precede bootable-media creation.

## Gates on each identified device

| Area | Required evidence |
| --- | --- |
| Physical identity and boot | Console boot log, architecture/model/controller IDs, kernel and boot-media hashes; explicit virtualization classification; cold boot reaches a usable ZunoOS session |
| Graphics | Real display scanout and connector/mode evidence, launcher/Settings/file workflow, window controls, bounded buffers; identify GPU driver and software versus GPU renderer separately |
| Input | Actual attached keyboard and pointer events correlated with visible UI changes; repeat after reconnect and resume; touch is a separate optional gate |
| Networking | Target-owned Ethernet or Wi-Fi link, address/route/DNS and a verified transfer to a named test endpoint; record interface/driver, transfer digest and reconnect behavior; distinguish untested radio paths |
| Audio | Identified ALSA device and known test signal, routing/volume controls, physical playback observation or documented loopback fixture; enumerate capture separately and do not infer audibility from device discovery |
| Suspend | Record supported sleep states, perform at least five real suspend/resume cycles with an independent wake/recovery path, prove suspend entry and resume from kernel evidence, then repeat graphics/input/network/audio checks |
| Footprint and reliability | Three cold boots, three idle RAM samples five seconds apart after 60 seconds settling, first-party/process PSS, idle CPU, installed packages and occupied disk; compare post-resume state and disclose all failures |

Suspend and boot tests interrupt the target. Schedule them only after the exact
machine and its recovery/wake route are established. Do not suspend the machine
that is the only control connection without an independent recovery mechanism.
Drivers present, kernel capability flags, successful systemctl return codes and
VM emulation do not alone prove functional hardware behavior.

## Implementation sequence

1. Collect target identity, current boot arrangement and peripheral inventory.
2. Build a separate hardware profile: boot media, target kernel/firmware, DRM/seat
   discovery, input discovery and output-size handling. Preserve QEMU profiles.
3. Bring up graphics and input first, then the selected minimal network service
   and audio path. Install only dependencies required by the identified devices;
   inventory added package versions and their disk/process costs.
4. Exercise workflows and recovery before suspend. Fix reproducible issues and
   repeat the affected checks on the same image and device.
5. Freeze image/source hashes and repeat the final cohort. Keep a per-device
   support matrix with pass, fail, unverified and explicitly excluded states.
6. Publish identified hardware, raw logs, scanouts/observations, exact limitations
   and resource measurements. M8 remains incomplete until both physical targets
   satisfy their required gates or exclusions are explicitly agreed and recorded.

No physical driver, networking, audio or suspend fix is claimed from static
inspection. Device-specific work depends on the target assignment.
