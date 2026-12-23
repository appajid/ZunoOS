# ZunoOS Architecture

**Version 2.1 · 22 December 2026.** How ZunoOS is installed, how it is built, and what it includes. The goal is a compact system with a modern, macOS-like desktop that runs Linux, Windows and Android apps.

This follows the original *NovaOS Architecture and Milestone Roadmap v1.1* (11 November 2026): minimal Debian, Rust platform services, C++ with Qt for applications, Flatpak with portals, signed A/B images and per-app Wine prefixes. App and Settings scope follows the *Standard Applications and System Settings Specification* (22 November 2026). It changes a few things, listed in [section 10](#10-changes-from-the-november-plan).

## Design principles

1. **Standard parts underneath, ZunoOS on top.** Use the standard Linux stack (systemd, Wayland, PipeWire, NetworkManager, freedesktop interfaces). ZunoOS writes only what users see and what makes it reliable.
2. **Compact.** One toolkit (Qt 6) for all bundled apps, a light compositor, and optional runtimes that cost nothing until used.
3. **Safe by default.** Read-only system, signed A/B updates, encrypted user data, one-click rollback.
4. **Every app is a normal app.** Linux, Windows and Android apps all appear in the same launcher and dock, through standard `.desktop` entries.

## 1. Installation flow

```
USB or VM image ─► Live session ─► ZunoOS Installer ─► Restart ─► Setup Assistant ─► Desktop
```

| Step | Screen | What happens |
|---:|---|---|
| 1 | Welcome | Language, then **Try ZunoOS** or **Install ZunoOS** |
| 2 | Keyboard | Layout with a test field |
| 3 | Disk | Pick a disk. Erase only, with a clear warning showing the disk's name and size |
| 4 | Account | Full name, user name, password. The same password unlocks the disk |
| 5 | Summary | Everything chosen, then **Install** |
| 6 | Installing | Progress bar. Writes the signed system to slot A, creates slot B and the encrypted data volume |
| 7 | Restart | Remove the installer media |
| 8 | Setup Assistant (first boot) | Wi-Fi, time zone, Light or Dark, privacy, optional Windows and Android support, recovery key shown once with a "saved it" check |

The installer is a small ZunoOS Qt app over the existing Rust backend (`installer/`). The live session uses the same image as the installed system.

## 2. Disk layout

| Partition | Size | Contents |
|---|---|---|
| EFI | 256 MiB | Boot loader |
| Boot | 256 MiB | Boot menu, per-slot signed boot records |
| System A | 3 GiB | Read-only system image |
| System B | 3 GiB | Second system image for updates |
| Data | rest | Encrypted with LUKS2: home folders, settings, Flatpak apps, Windows prefixes, Android data |

## 3. Boot flow

```
Firmware ─► Boot menu ─► Kernel + initramfs ─► Boot check ─► Unlock data ─► systemd ─► Login ─► Desktop
```

- **Boot menu** is hidden unless a key is held or the last start failed. It offers the current version, the previous version and Recovery.
- **Boot check** verifies the whole system image against its signed record before anything is mounted (`bootcheck/`).
- **Unlock** happens at the login screen where possible. Until then, a graphical password prompt replaces the text prompt.
- A start that fails its health check returns to the previous version automatically.

## 4. System layers

```
┌──────────────────────────────────────────────────────────────┐
│ Apps: ZunoOS apps · Linux (Flatpak) · Windows (Wine) · Android│
├──────────────────────────────────────────────────────────────┤
│ ZunoOS desktop: Menu bar · Dock · Spotlight · Launchpad ·     │
│ Control Centre · Notifications · Lock screen                 │
├──────────────────────────────────────────────────────────────┤
│ labwc Wayland compositor · xdg-desktop-portal                 │
├──────────────────────────────────────────────────────────────┤
│ Services: NetworkManager · PipeWire · BlueZ · UPower · polkit │
│ · udisks2 · ZunoOS updater and boot check                    │
├──────────────────────────────────────────────────────────────┤
│ systemd · Linux kernel · Debian 13                            │
└──────────────────────────────────────────────────────────────┘
```

### The macOS-like desktop

| Part | Behaviour | Built as |
|---|---|---|
| Menu bar (top) | Zuno menu on the left (About, Settings, App Center, Sleep, Restart, Shut Down, Lock, Log Out). Active app name. Clock, Wi-Fi, sound, battery and Control Centre on the right | `zuno-menubar`, layer-shell surface |
| Dock (bottom) | Pinned and running apps with a dot under running ones, Launchpad, Trash. Magnify on hover, optional auto-hide | `zuno-dock`, uses foreign-toplevel |
| Spotlight | Super+Space. Searches apps, files and settings | `zuno-spotlight` |
| Launchpad | Full-screen grid of all apps | Part of `zuno-spotlight` |
| Control Centre | Wi-Fi, Bluetooth, volume, brightness, Dark Mode, Do Not Disturb | Part of `zuno-menubar` |
| Notifications | Banners top right, history in Control Centre | `zuno-notify`, standard notification D-Bus API |
| Windows | Close, minimise and zoom buttons on the left, rounded corners, shadows, snap to halves | labwc theme and settings |
| Mission Control | Overview of open windows and workspaces | Later |
| Lock and login | Blurred wallpaper, clock, avatar and password | `zuno-greeter` with greetd; lock via ext-session-lock |

Shell parts are C++ with Qt 6 and use Wayland layer-shell. One ZunoOS Qt style themes the shell and every bundled app the same way. The look is macOS-like in layout only. All artwork, icons and wallpapers are ZunoOS originals, with no Apple assets, as the November specification requires. Typeface Inter, one icon theme, wallpapers and colours from the current ZunoOS design.

## 5. Bundled apps and utilities

Three tiers, from the November app specification. Tier 1 is in the signed system image. Tier 2 is offered in App Center. Tier 3 installs separately.

### Tier 1 · Installed by default (15)

| Function | App | Source |
|---|---|---|
| Files | PCManFM-Qt | Debian |
| System Settings | ZunoOS Settings | ZunoOS |
| Terminal | QTerminal | Debian |
| Text Editor | FeatherPad | Debian |
| Calculator | KCalc | Debian |
| Image Viewer | LXImage-Qt | Debian |
| Document Viewer | qpdfview | Debian |
| Media Player | Haruna | Debian |
| Archive Manager | LXQt Archiver | Debian |
| Screenshot | Built into the desktop (Shift+Super+3, 4) | ZunoOS |
| System Monitor | QPS | Debian |
| Software Center | ZunoOS App Center (Linux, Windows and Android apps) | ZunoOS |
| Software Updater | Settings, Software Update page | ZunoOS |
| Help | ZunoOS Help, offline | ZunoOS |
| Welcome | Setup Assistant | ZunoOS |

Firefox ESR is also preinstalled, as the specification expects for a consumer release.

### Tier 2 · Offered in App Center (12)

Web browser (preinstalled), Mail, Calendar, Contacts, Notes, Clock, Font Manager, Character Map, Disk Utility, Backup, Camera, Voice Recorder. Each is a light Qt app from Debian or Flathub, picked when App Center is built. Backup and Disk Utility also appear inside Recovery.

**Office suite: GenOffice** (Docs, Sheets, Slides, PDF; Apache 2.0, by Genspark). It is offered in App Center, not preinstalled, because it is built on Electron and is several hundred megabytes. Its Linux packages (.deb, AppImage) exist for x86-64 only, from version 0.10.63; on ARM64 it is shown with a note and can be installed once an ARM64 Linux build exists. The App Center downloads the AppImage from GitHub, checks its SHA-256, and unpacks it into the home folder, so the read-only system is not touched. ZunoOS does not include or offer LibreOffice.

### Tier 3 · Creative apps

Pagenor, Imagenor, Vectnor, Docnor, Fontnor and RamshaMail install separately and are versioned on their own. None ships in the base image.

Each Debian app is checked for size, Wayland behaviour and theming in Phase 2. A heavier KDE app replaces one only where the light one fails a basic task.

### System Settings (24 pages)

Appearance · Desktop & Dock · Displays · Sound · Network · Bluetooth · Keyboard · Mouse & Touchpad · Printers & Scanners · Language & Region · Date & Time · Notifications · Privacy & Security · Users & Accounts · Applications · Storage · Power & Battery · Accessibility · Software Update · Backup & Recovery · Search · Fonts · Developer · About.

One Qt app with a search field and a sidebar. Each page talks to the standard service behind it (NetworkManager, BlueZ, PipeWire, CUPS, UPower, AccountsService, logind). A control that cannot work on this machine is hidden or says why. No switch that does nothing.

### Languages

Unicode throughout, HarfBuzz shaping and fontconfig fallback. Noto fonts for Telugu, Devanagari, Tamil, Kannada and Malayalam are already in `assets/fonts/`, with Bengali, Gujarati and Gurmukhi to add. Input methods through Fcitx 5.

## 6. Running apps

| Family | How | First start |
|---|---|---|
| Linux | Flatpak from Flathub, plus Debian packages in the base | Instant |
| Windows | Wine on x86-64 (from Flathub, on first use). Hangover (Wine with FEX and Box64) on ARM64, part of the image. Double-clicking an `.exe` opens a short installer sheet. One prefix per app | Windows support downloads once, about 300 MB |
| Android | Waydroid. Each Android app gets its own launcher icon and window | Android support downloads once, about 1 GB |

Apps reach files and devices through xdg-desktop-portal, so permissions are standard and the user is asked.

## 7. Updates and recovery

- **System updates:** signed images to the other slot, verified, then used at the next restart. Shown in Settings, Software Update. Rollback from the boot menu or Recovery.
- **App updates:** Flatpak, Wine and Android apps update separately in App Center.
- **Recovery:** roll back, repair boot records, reinstall the system without touching the data volume, unlock with the recovery key, copy files out.

## 8. Targets

Proposed, measured on accelerated VMs and the ThinkPad:

| Measure | Target |
|---|---|
| Installed system image | Under 2.5 GB |
| Idle memory after login | Under 500 MiB (the November plan allowed 750) |
| Power button to desktop | Under 15 s on an SSD |
| Settings and launcher open, warm | Under 0.5 s |
| Native app opens | Under 1 s |
| Windows app opens, after first start | Under 5 s |
| Android app opens, after first start | Under 5 s |

## 9. What changes from the current code

| Keep | Replace with standard parts | Retire |
|---|---|---|
| `updater/`, `trust/`, `bootcheck/` | Weston with **labwc** | `hardware-native/` single-program shell |
| `installer/` backend, `rescue/` | Custom app packs with **Flatpak, Wine, Waydroid** | `controls/` broker, replaced by NetworkManager, PipeWire and polkit |
| `auth/` session and lock logic, as reference | Text password prompt with a graphical one | `compatibility/`, `desktop-runtime/`, `platform/`, `wifi-recovery/` once their replacements work |
| Design: wallpapers, colours, logo | Custom login with **greetd** | |

Retired code stays in Git history.

## 10. Changes from the November plan

| November plan | Now | Why |
|---|---|---|
| Prototype a Rust compositor with Smithay, after a feasibility gate | Use labwc for version 1. A Rust compositor stays a later option | The prototype became Weston with a hand-drawn shell and no toolkit. A maintained compositor gives accessibility, input methods, scaling and screen sharing now |
| Qt C++ apps | Kept, now actually used | The current shell draws every page with Cairo instead of Qt, which is why it does not look or behave like a standard desktop |
| Every milestone proved with recorded results, clean reruns and full evidence | One regression run per release candidate, one results page | Section 8 of the November plan led to 30 milestone stages, six revisions of 1.3.19 and 24,000 evidence files without a Beta |
| Mobile edition and touch shell | After the desktop release | Focus |
| Android not covered | Waydroid, as an optional runtime | Required for the Linux, Windows and Android goal |
| Six required documents, a `verification/` folder and evidence for every increment | This architecture, the roadmap, and one results page per candidate. App inventory and Settings coverage are the tables above | Same reason as the evidence rule |
| "Avoid imitating macOS" | macOS-like layout with original ZunoOS artwork | Owner request, 22 December |
