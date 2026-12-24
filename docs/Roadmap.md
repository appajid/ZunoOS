# ZunoOS Roadmap

**Version 2 · 22 December 2026.** Replaces the 110-item competitive roadmap of 18 December, which stays in Git history under the tag `before-compact`.

## Goal

A compact desktop operating system for x86-64 and ARM64 with a modern, macOS-like desktop that runs Linux, Windows and Android apps smoothly and quickly. The structure is in [Architecture](Architecture.md).

## Rules

1. **One build.** One script builds each system from a pinned Debian snapshot. No system is made by patching the previous one.
2. **Few versions.** Development builds are `1.4.0-dev.N`, unsigned and never handed out. Only a release candidate is signed. Fixes are collected into the next candidate, not issued one at a time.
3. **Test what users do.** Each candidate gets one run of the regression suite in `tests/r6/` and one hands-on session per architecture. Results go on one page per candidate.
4. **Measure speed with real acceleration.** Use KVM on x86-64 and HVF on Apple Silicon. Emulated x86-64 timings are not performance results.
5. **Keep the repository lean.** Build outputs, VM disks and logs stay out of Git. Each candidate keeps one results page.

## Phase 1 · Clean base

- [x] One build script from Debian 13: system image, initramfs, live installer image (`scripts/build-image.sh`, package lists in `config/packages/`). Built and used on ARM64 (Docker on the Mac). x86-64: ready to build (`scripts/build-in-docker.sh amd64`, emulated on Apple Silicon, slow), with microcode and PC firmware from `config/packages/amd64.list`.
- [ ] Boot the live system in QEMU on both architectures (`tests/vm/boot-live.sh`). ARM64 done; x86-64 waits for its build.
- [x] Installer backend for real disks (`installer/zuno-install-disk`) with the Architecture layout: EFI, boot, two 3 GiB system slots, encrypted data. Checked on a 20 GB disk image: partitions, verified system copy, account, boot menu, UEFI loader; then a UEFI boot in QEMU on NVMe and virtio reached the signed-record and payload check, which passed.
- [x] Boot checker accepts 3 GiB systems, `zunoos-<arch>` updates and `1.4.0-dev.N` versions; it resolves `root=PARTLABEL=` itself. 13 tests pass.
- [x] Boot the new image from disk: password prompt, writable `/etc`, `/var` and `/home` (`config/boot`). ARM64 VM, December 2026.
- [ ] Faster boot check: hashing a 3 GiB system at every start costs seconds; move to dm-verity.
- [x] Unlock the encrypted data partition by partition label with Debian's cryptsetup and a Plymouth prompt (`config/boot`, prompt by `zuno-askpass`). ARM64 VM.
- [x] Use Debian's kernel instead of the custom 7.3.4-zuno kernel.
- [ ] Keep the signed A/B updater, boot records and rescue repair. 1.4 updates: RAUC bundles signed with the owner's update key, from GitHub releases (Settings > Software Update); to check with a real update in the VM.
- [x] labwc, PipeWire, NetworkManager, BlueZ, UPower, polkit and portals running in a plain session (ARM64 VM).

## Phase 2 · Desktop

- [x] Menu bar and Dock in Qt 6 (`shell/`), checked on labwc in a headless session.
- [x] Spotlight (apps, files without an index, calculator) and Launchpad (`zuno-spotlight`).
- [x] Control Centre (Wi-Fi, Bluetooth, Do Not Disturb, brightness, sound) and notification banners (`zuno-notify`). Do Not Disturb and banners checked here; Wi-Fi, Bluetooth, brightness and sound need the VM boot to check.
- [x] Login with greetd (zuno-greeter) and screen lock (zuno-lock, swaylock).
- [x] macOS-like window theme (`config/theme/ZunoOS`), Inter typeface, ZunoOS wallpapers. Left-hand window buttons need Debian 13's labwc 0.8.
- [ ] Standard apps from the [list](Architecture.md#5-bundled-apps-and-utilities).

## Phase 3 · Install, setup and ZunoOS apps

- [x] App Center offers GenOffice as the office suite: newest AppImage from its GitHub releases, checked against GitHub's SHA-256, unpacked in the home folder (no password), with updates and removal. On ARM64 it is listed but cannot be installed until an ARM64 Linux build exists.

- [x] Graphical Installer (`zuno-installer`): language, keyboard, disk, account, time zone, summary, progress, restart. Opens in the live session. Checked end to end in the headless desktop onto a 20 GB disk image.
- [x] Graphical login screen (`zuno-greeter`, in cage) for installed systems: clock, account, password, other accounts, Restart and Shut Down. Checked against a strict stand-in for greetd, including a wrong password.
- [x] Install inside the VM onto a second virtual disk, then start the installed system: UEFI, ZunoOS loader, slot A, disk password, login (23 December, ARM64, Mac). Found and fixed: no keyboard driver at the disk password prompt; nothing cleared the trial mark, so a second start would have failed.
- [ ] Repeat with the fixes: restart the installed system twice; then an update to slot B and back. (23 December: the restart still failed; the service that clears the trial mark named the wrong mount unit and never ran. Fixed.)
- [x] Settings: Network (Wi-Fi list, join with password, wired status), Bluetooth (pair, connect, forget), Sound (devices, volume, mute), Date & Time (automatic time, time zone, 24-hour clock), Battery & power mode. Tested here with stand-in tools; to check in the VM on the installed system.
- [x] Setup Assistant at first sign-in: Welcome, Wi-Fi (when present), Appearance, Dock, tips. Closing it counts as done; the live session skips it.
- [x] App Center in three sections: Linux Apps (Flathub, GenOffice), Windows Apps (a short list of programs that usually work with Wine, not yet each tried on ZunoOS; installers from the winget catalogue, SHA-256 checked) and Android Apps (F-Droid, newest APK for this processor, SHA-256 checked), each with categories; Discover mixes the best of all three; search can be narrowed to one kind. Android says it is a tablet. Tested here with stand-in catalogues; to check in the VM.
- [x] Settings > Users: your account, Change Password (changes the disk password in the same step, and puts it back if the account change fails), add and remove people (administrator password). Tested here with test accounts and a test encrypted file; to check in the VM.
- [x] Settings > Language & Region: language and formats per person (applied at next login), with a live example; "Use for Login Screen" sets the computer's default through localectl. To check in the VM.
- [x] Settings > Accessibility: text size (ZunoOS apps and other Qt apps), pointer size, zoom the screen with Super + = / − / 0 (labwc magnifier), reduce motion (no Dock magnification). No screen reader yet. To check in the VM.
- [x] Settings > Software Update: signed updates from GitHub releases, installed to the other system slot with automatic fallback (`scripts/update-signing.sh`).
- [x] Settings > Backup: hourly backups of the home folder to an external drive (rsync snapshots, unchanged files shared), thinned to hourly/daily/weekly; erase a FAT/exFAT/NTFS drive for backups; open backups to get files back. Not encrypted yet. To check in the VM.
- [x] Settings > Printers: driverless printers (IPP Everywhere/AirPrint/Mopria) found on the network and by USB, add by address, default, test page, jobs. No scanning yet. To check with a real printer.
- [x] Settings > Privacy & Security: screen lock (swaylock; Super+L, Ctrl+Super+Q, after idle, before sleep), Flatpak app permissions (internet, files, devices, microphone), disk encryption status, clear recent files.
- [x] Typing Indian scripts: Settings > Keyboard > Input Sources (Telugu, Hindi, Tamil, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi, Odia; phonetic or InScript), Ctrl+Space to switch (Fcitx 5 + m17n).
- [x] Other apps follow Light/Dark and the accent colour: Qt apps (qt6ct colour scheme), GTK apps (settings.ini), Flatpak apps (override: ADW_DEBUG_COLOR_SCHEME, GTK_THEME). They change when next opened.
- [ ] Start screen that keeps the computer maker's logo (Plymouth two-step with the firmware's BGRT picture; ZunoOS logo when there is none), a spinner, and the disk password in the same place; no wait at the firmware boot menu (efibootmgr -t 0; VM test uses splash-time=0). To check in the VM.
- [x] One password at start-up: unlocking the disk also signs the person in (greetd initial session, first start only); the login screen asks after logging out. To check after a fresh install.
- [ ] Setup Assistant at first login (Wi-Fi, appearance, privacy).
- [ ] Known issue, VM only: black patches around the Dock when the pointer moves over it (QEMU display on macOS). Recheck on real hardware before deciding on a fix.
- [x] System Settings (`zuno-settings`), first 8 of 24 pages: Appearance (light, dark, auto, accent, wallpaper), Desktop & Dock, Displays, Keyboard, Mouse & Touchpad, Notifications, Storage, About. Checked in the headless desktop; dark mode switches the menu bar, Dock, Settings and window title bars together.
- [ ] Settings pages that need system services, checked in the VM: Network, Bluetooth, Sound, Date & Time, Users & Accounts, Power & Battery, Language & Region, Printers & Scanners, Privacy & Security.
- [ ] Settings: Applications, Search, Fonts, Developer.
- [x] App Center, Linux apps from Flathub: Discover, categories, search, app pages with screenshot, Get/Open/Remove, Installed, Updates (all or one). Works from the Flathub catalog offline; LibreOffice is not listed. Tested here with a stand-in Flatpak; to check in the VM.
- [x] Windows apps on x86-64 (Wine Mono and Gecko prompts turned off per app): double-clicking an .exe or .msi opens a sheet (Install / Run Once); Wine comes from Flathub (org.winehq.Wine) on first use; one prefix per app; Launchpad entries from the installer's shortcuts; listed and removable in App Center. Tested here with a stand-in Wine.
- [x] Windows apps on ARM64 (checked 23 December: 7-Zip installed and opened in the VM): Hangover 11.16 (Wine with FEX and Box64) is part of the ARM64 image (decided 23 December: in the image rather than downloaded later); the same sheet uses it. To check in the VM.
- [x] Android apps (checked 24 December: Notepad Free installed and opened in its own window in the ARM64 VM, after the software-drawing setting was moved to waydroid.cfg): Waydroid from trixie-backports in the image; double-clicking an .apk opens a sheet; Android support (about 800 MB) is set up on first use with the admin password; apps open in their own windows; Android's system apps are hidden; listed and removable in App Center. Software drawing in VMs. Tested here with a stand-in; to check in the VM.
- [ ] Meet the [targets](Architecture.md#8-targets) on accelerated VMs.

## Phase 4 · Closed Beta (x86-64)

- [ ] One signed candidate from the build script: `scripts/build-in-docker.sh amd64 1.4.0-beta.1`, then `scripts/publish-release.sh` (see [Beta release](Beta-Release.md)).
- [ ] Lenovo ThinkPad 3259T2Q: install, update, rollback, Wi-Fi, audio, suspend.
- [ ] Five to ten testers for two weeks. Fix blockers, then release.
- [ ] Owner decisions: licence, independent reviewer.

The 1.3.19 R6 key enrollment (`scripts/r6/`) is dropped: 1.4 replaces that line and uses its own update key.

ARM64 stays virtual-only until a physical board is chosen.

## After Beta

Mission Control, Secure Boot, TPM, gaming, multi-monitor, phone layout, cross-device features, macOS research and the optional Windows VM. These are deliberately deferred.

## Open issues carried over

- CORE-01 kernel panic: probably an emulator race. Close with a KVM run. See [analysis](CORE-01-int3-Panic.md).
- The shipped 1.3.19 shell source is not in Git. Version 1.4.0 uses the Git source.
