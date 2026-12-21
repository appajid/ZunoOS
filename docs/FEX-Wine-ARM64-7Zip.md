# ZunoOS | x64 Windows 7-Zip on ARM64

15 December 2026 · Functional prototype passed in QEMU · Physical ARM64 pending

**Decision** — Keep this runtime optional. 7-Zip worked across a cold boot. Cold memory demand needs improvement before including it in a low-memory desktop release.

## What ran

Signed Managed Alpha 1.3.16 slot B, Linux 7.3.4-zuno-m12 aarch64, 4 KiB pages.
QEMU 11.1.2 with HVF on the Mac, two virtual CPUs and 1 GiB RAM. No guest NIC,
nested VM, Windows OS image or global binfmt registration was used. The test
used a disposable child of the earlier ARM64 pressure fixture. Both boots used
a temporary QA serial console with the original GRUB configuration restored
after startup. The guest reached the graphical login and desktop both times.

The unsigned add-on combines two ARM64 [FEX](https://github.com/FEX-Emu/FEX)
executables from the [FEX PPA](https://launchpad.net/~fex-emu/+archive/ubuntu/fex)
2612.1-1~n with Debian amd64 Wine 10.0~repack-6 from the earlier r11 Wine pack.
The signed repository metadata and package hashes were checked. The existing
[7-Zip 26.06 x64 installer](https://github.com/ip7z/7zip/releases/download/26.06/7z2606-x64.exe)
matched its project SHA-256 pin. Authenticode was not independently verified.
The service used an unprivileged UID, a private network and read-only runtime
mounts. The host supplied the executables and QA scripts via a read-only share.

## Verified workflow

1. The runner verified the pinned release CMS, index and source inventory.
   A fresh Wine environment initialized. The silent installer completed.
   Both 7z.exe and 7zFM.exe had Windows PE machine type 0x8664.
2. The installed Windows CLI created a ZIP containing a 35-byte text file.
   The graphical 7-Zip File Manager showed the path, name and size. Alt+F4
   closed the window, followed by a clean desktop shutdown.
3. Signed rescue prepared the next isolated console fixture. A new ARM64 VM
   booted from that child without the full amd64 root media. The graphical
   file manager reopened the same ZIP. The aligned address and listing
   regions matched pixel for pixel. The archive, source text and both 7-Zip
   executables passed SHA-256 checks. Windows 7-Zip tested and extracted the
   ZIP. The recovered text matched the source byte for byte and by SHA-256.
4. The silent uninstaller removed the GUI and CLI executables while preserving
   the source text and ZIP. Both files passed checksum verification again.
   No service UID processes remained. The desktop shut down cleanly.
5. Both QEMU disk consistency checks passed. After each shutdown the signed
   root payload and complete 1 GiB slot B matched their reference hashes.
   No signed system image was modified.

## Measurements

| Observation | First launch after install | First launch after cold boot |
|---|---:|---:|
| Service request to compositor focus transfer | 4.737 s | 8.663 s |
| Combined process PSS with archive open | 294.21 MiB | 614.73 MiB |
| Service peak including file cache | 300.21 MiB | 768 MiB |
| Guest MemAvailable with archive open | 518.04 MiB | 131.82 MiB |

These are individual samples. Focus was measured from the host control request
until the desktop lost focus. Screenshots separately established rendered
content. Neither timing includes OS boot. Setup took 49.55 s for the service
including Wine initialization, compaction, installation and archive creation.
The installer itself took 4.66 s of guest uptime. Setup peaked at 762.2 MiB.
The cold GUI reached its 768 MiB limit and recorded reclaim events with no
OOM kill. The cold uninstall also reached the cap. The post-install process
check originally used an unavailable ps tool. The corrected /proc check passed
after cold uninstall. Only that final process check is counted.

## Footprint and fixes

- Wine could not find kernel32.dll or wine.inf through FEX alone. A private
  read-only merged /usr exposed the Wine resources to the service. Including
  x64 dash and its sh link fixed the Debian wineserver wrapper exit 127.
- The compact x64 library tree occupies 15.04 MiB. The 403.19 MiB amd64
  source image was attached only during setup in the accepted run.
- Replacing 676 byte-identical Wine files with links to the pinned read-only
  pack reduced the prefix before app installation from 773 to 102.09 MiB.
  The whole test user directory occupied 106.61 MiB on cold reopen. The Wine
  pack occupies 218.39 MiB and FEX plus FEXServer occupy 4.72 MiB. Combined
  active storage is about 345 MiB excluding fixtures, installer and test disks.
  First setup still writes the full prefix temporarily. The Seagate QCOW2
  overlay retains those blocks. Shared links require the same Wine pack.
- Wine logged OLE/RPC, SetupAPI, Bluetooth driver and disabled menu helper
  errors. The observed 7-Zip operations worked. Other apps, device integration,
  graphical installer, Files double-click and launcher registration remain
  unqualified. This test does not establish general Windows compatibility.
- The first cold fixture attempt stopped at a host shared-memory allocation
  error before boot. The retry used a new overlay. Only slim1 and cold2 count
  as passing runs. Probe and failed logs are retained separately.

## Evidence and reproduction

Large files reside under /Volumes/Seagate/ZunoOS-fex-wine-r1.
Results reside under /Volumes/Macintosh HD2/ZunoOS/build/fex-wine-r1.
The prototype directory contains the runner and setup notes. From the
evidence folder, run `python3 -B audit.py slim1 cold2` to repeat the log,
hash and screenshot checks. Each arm64 run directory holds boot.log, the
screenshots and result.json. The public repository and release are unchanged.

| SHA-256 identity | Value |
|---|---|
| ZIP | 42e5c478d6266a53a5717d578e4283716415e1c1c5866c1ce1bc155e00fc9997 |
| Original and extracted text | 463a0c20b285df74241e8e6d33f7a18d6dcd4b4f6b459b1b3a6f70ef63c9eebe |
| Slot B partition | eef45980d5168d2cc976de6a1c9d066f04a89c4bb677dfff5d66b9dfcc8e5b67 |
