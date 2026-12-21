# ARM64 FEX and Wine test for ZunoOS 1.3.16

This is a QA prototype for the pinned x64 7-Zip 26.06 installer. It runs on a
fresh child of the existing 1.3.16 slot B ARM64 QEMU test disk. The QA harness
uses the project login fixture locally, adds a temporary serial test console
and restores the boot configuration at the start of each session. Run only
against disposable test disks. This does not change the signed release.

## Inputs

Use the project checkout on the original Mac with QEMU HVF, Python, Pillow,
OpenSSL, Tesseract, the local QA configuration and both external volumes.
Verify the storage mapping with `python3 scripts/start-storage-builder.py --check-storage`.
Keep the 1.3.16 pressure fixture and all QEMU backing chains in place.

The staging directory is `/Volumes/Seagate/ZunoOS-fex-wine-r1`. The runner
checks each input before launch. The original media are retained there.

- root.squashfs and windows.squashfs are the Debian amd64 r11 assets from
  `build/desktop-app-integration-r1/r11/amd64`. The former supplies only a
  small selection of x64 libraries, loader, shell and uname during setup.
  The cold test attaches only windows.squashfs and the read-only payload.
- payload/7z2606-x64.exe is the existing guided installer fixture from
  `build/guided-7zip-r1/fixtures`, pinned by SHA-256.
- payload/FEX and payload/FEXServer are the two executables extracted from
  fex-emu-armv8.0 version 2612.1-1~n for ARM64, Ubuntu noble FEX PPA.
  The signed InRelease, key, compressed package list and verification log
  are preserved in the HD2 results folder under sources. The verified .deb
  stays on Seagate. No package manager or desktop configuration is changed.
- payload also contains exact copies of these four shell scripts.
  Never put additional files in this directory. QEMU exports it read-only.
  All setup and test commands are confined to the QA child guest.

## Repeat

From the project root choose new labels on every run. For example

```sh
python3 -B scripts/prototype-fex-wine.py install2 install
python3 -B scripts/prototype-fex-wine.py reopen2 cold install2
```

Only a successful first phase produces the result required by the second.
The second creates a serial fixture overlay through the signed rescue image
and starts a new QEMU process. It opens the ZIP in the Windows file manager,
tests and extracts with the Windows CLI, uninstalls silently and checks both
files again. Check both archive screenshots for the correct filename.
The reported focus timing ends at compositor focus transfer. Inspect the
screenshot separately for actual content. PSS is summed across the service
processes after rendering. The setup cgroup peak includes file cache.

## Limits

The compatibility stack is experimental, separately mounted and unsigned.
No global binfmt registration or permanent FEX service is installed. Use
only this fixture. Broader rollout needs an authenticated dependency pack,
dedicated account provisioning, GUI installer and launcher integration,
and update tests for the shared Wine system files. Changing the backing
Wine pack may invalidate these links. Physical ARM64 remains pending.
