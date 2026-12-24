#!/bin/bash
# Build the ZunoOS system for one architecture from Debian 13.
#
#   sudo scripts/build-image.sh amd64|arm64 OUTDIR [VERSION, default 1.4.0-dev.1]
#
# Output in OUTDIR:
#   root.sqfs      read-only system root (the image RAUC writes to a slot)
#   vmlinuz        Debian kernel
#   initrd.img     initramfs with live-boot, cryptsetup and, when TOOLS is set,
#                  the boot checker
#   live.img       ext4 disk holding live/filesystem.squashfs, for VM tests
#   usb.img        the ZunoOS USB: write it to a USB stick to try or install
#                  ZunoOS on a UEFI computer (needs dosfstools, mtools, fdisk)
#   packages.tsv   every installed package and version
#   SHA256SUMS
#
# Optional environment:
#   TOOLS=dir      zuno-bootcheck, zuno-update and trust/update/*.pem for this
#                  architecture. Without it the image is live-only.
#
# Runs on a Debian or Ubuntu Linux builder as root. A foreign architecture
# needs qemu-user-static with binfmt. Packages come from the pinned Debian
# snapshot in config/build.env.
set -euo pipefail
export LC_ALL=C TZ=UTC
umask 022
trap 'echo "BUILD failed at line $LINENO" >&2' ERR

arch=${1:?amd64 or arm64}; out=${2:?output directory}; version=${3:-1.4.0-dev.1}
case "$arch" in amd64|arm64) ;; *) echo "unknown architecture $arch" >&2; exit 64 ;; esac
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-(dev|beta|rc)\.[0-9]+)?$ ]] || { echo "version must be X.Y.Z or X.Y.Z-dev.N, -beta.N or -rc.N" >&2; exit 64; }
[ "$(id -u)" = 0 ] || { echo "run as root" >&2; exit 1; }
for t in mmdebstrap mksquashfs mke2fs; do command -v $t >/dev/null || { echo "missing $t" >&2; exit 1; }; done
[ ! -e "$out" ] || { echo "$out exists; choose a new directory" >&2; exit 1; }

repo=$(cd "$(dirname "$0")/.." && pwd -P)
. "$repo/config/build.env"
export SOURCE_DATE_EPOCH
mirror="https://snapshot.debian.org/archive/debian/$ZUNO_SNAPSHOT/"
security="https://snapshot.debian.org/archive/debian-security/$ZUNO_SNAPSHOT/"
mkdir -p "$out"; out=$(cd "$out" && pwd -P)
work=$(mktemp -d /var/tmp/zuno-build.XXXXXX)
root=$work/root sdk=$work/sdk
cleanup() {
  for r in "$root" "$sdk"; do
    for m in dev/pts dev proc sys; do mountpoint -q "$r/$m" 2>/dev/null && umount -l "$r/$m"; done
  done
  rm -rf "$work"
}
trap cleanup EXIT

case "$arch" in amd64) grub_efi=grub-efi-amd64-bin ;; arm64) grub_efi=grub-efi-arm64-bin ;; esac
list() {  # package list file -> comma-separated, comments removed, @ARCH@ filled in
  grep -hv '^\s*#' "$@" | sed '/^\s*$/d; s/@ARCH@/'"$arch"'/; s/@GRUB_EFI@/'"$grub_efi"'/' | paste -sd, -
}
strap() {  # strap TARGET PACKAGES
  mmdebstrap --mode=root --variant=minbase --architectures="$arch" \
    --components="main non-free-firmware" \
    --aptopt='Acquire::Check-Valid-Until "false"' \
    --aptopt='APT::Install-Recommends "false"' \
    --aptopt='Acquire::Retries "5"' \
    --include="$2" "$ZUNO_SUITE" "$1" \
    "deb $mirror $ZUNO_SUITE main non-free-firmware" \
    "deb $mirror $ZUNO_SUITE-updates main non-free-firmware" \
    "deb $security $ZUNO_SUITE-security main non-free-firmware"
}
in_root() {  # in_root ROOT COMMAND... with /proc, /sys and /dev available
  local r=$1; shift
  for m in proc sys dev dev/pts; do mountpoint -q "$r/$m" || mount --bind "/$m" "$r/$m"; done
  chroot "$r" "$@"
}

echo "== 1/6 Debian system root ($arch, snapshot $ZUNO_SNAPSHOT)"
lists=("$repo"/config/packages/{system,services,desktop,apps}.list)
[ -f "$repo/config/packages/$arch.list" ] && lists+=("$repo/config/packages/$arch.list")   # e.g. microcode on x86-64
strap "$root" "$(list "${lists[@]}")"

# Windows apps on ARM64: Hangover, which is Wine with the FEX and Box64
# emulators, from its GitHub release for Debian 13. The download is checked
# against the SHA-256 GitHub lists for it, then installed with apt so its
# dependencies come from the same Debian snapshot.
if [ "$arch" = arm64 ]; then
  echo "-- Windows support: Hangover $ZUNO_HANGOVER"
  hdir=$work/hangover; mkdir -p "$hdir"
  python3 - "$ZUNO_HANGOVER" "$hdir" <<'PY'
import hashlib, json, sys, urllib.request
ver, dest = sys.argv[1], sys.argv[2]
name = f"hangover_{ver}_debian13_trixie_arm64.tar"
api = f"https://api.github.com/repos/AndreRH/hangover/releases/tags/hangover-{ver}"
req = urllib.request.Request(api, headers={"User-Agent": "ZunoOS-build", "Accept": "application/vnd.github+json"})
assets = json.load(urllib.request.urlopen(req, timeout=60))["assets"]
asset = next((a for a in assets if a["name"] == name), None)
if not asset:
    sys.exit(f"Hangover {ver} has no {name}")
data = urllib.request.urlopen(asset["browser_download_url"], timeout=900).read()
got = hashlib.sha256(data).hexdigest()
want = (asset.get("digest") or "").removeprefix("sha256:")
if want and want != got:
    sys.exit(f"{name}: SHA-256 {got} is not the {want} GitHub lists")
open(f"{dest}/{name}", "wb").write(data)
print(f"{name} {len(data)} bytes, sha256 {got}" + ("" if want else " (GitHub lists no digest)"))
PY
  tar -xf "$hdir"/hangover_*.tar -C "$hdir"
  mkdir -p "$root/var/tmp/hangover"
  find "$hdir" -name '*.deb' -exec cp {} "$root/var/tmp/hangover/" \;
  ls "$root"/var/tmp/hangover/*.deb
  # apt inside the system root needs a name server for the duration.
  [ -e "$root/etc/resolv.conf" ] || [ -L "$root/etc/resolv.conf" ] && mv "$root/etc/resolv.conf" "$work/resolv.conf.orig"
  cp -L /etc/resolv.conf "$root/etc/resolv.conf"
  in_root "$root" sh -c 'apt-get -o Acquire::Check-Valid-Until=false -o Acquire::Retries=5 -qq update &&
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends /var/tmp/hangover/*.deb &&
    apt-get clean && rm -rf /var/lib/apt/lists/* /var/tmp/hangover'
  rm -f "$root/etc/resolv.conf"
  [ ! -e "$work/resolv.conf.orig" ] && [ ! -L "$work/resolv.conf.orig" ] || mv "$work/resolv.conf.orig" "$root/etc/resolv.conf"
  in_root "$root" sh -c 'command -v wine' || { echo "Hangover installed no wine command" >&2; exit 1; }
fi

# Android apps: Waydroid, from Debian's trixie-backports in the same snapshot.
# The Android system itself (about 800 MB) is downloaded on first use.
echo "-- Android support: Waydroid (trixie-backports)"
echo "deb $mirror $ZUNO_SUITE-backports main" > "$root/etc/apt/sources.list.d/zuno-backports.list"
[ -e "$root/etc/resolv.conf" ] || [ -L "$root/etc/resolv.conf" ] && mv "$root/etc/resolv.conf" "$work/resolv.conf.orig"
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
in_root "$root" sh -c 'apt-get -o Acquire::Check-Valid-Until=false -o Acquire::Retries=5 -qq update &&
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends -t '"$ZUNO_SUITE"'-backports waydroid &&
  apt-get clean && rm -rf /var/lib/apt/lists/*'
rm -f "$root/etc/resolv.conf" "$root/etc/apt/sources.list.d/zuno-backports.list"
[ ! -e "$work/resolv.conf.orig" ] && [ ! -L "$work/resolv.conf.orig" ] || mv "$work/resolv.conf.orig" "$root/etc/resolv.conf"
# The container starts when Android support is set up, not at every start-up.
in_root "$root" systemctl disable waydroid-container.service >/dev/null 2>&1 || true

echo "== 2/6 ZunoOS programs, compiled for $arch"
strap "$sdk" "$(list "$repo/config/packages/sdk.list")"
mkdir -p "$sdk/src"
cp -r "$repo/shell" "$sdk/src/"
in_root "$sdk" sh -c 'cmake -S /src/shell -B /src/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr >/dev/null && ninja -C /src/build'
grep -q 'ZUNO_LAYER_SHELL=1' "$sdk/src/build/build.ninja" || { echo "LayerShellQt not found in the SDK" >&2; exit 1; }
install -m755 "$sdk/src/build/zuno-menubar" "$sdk/src/build/zuno-dock" \
  "$sdk/src/build/zuno-spotlight" "$sdk/src/build/zuno-notify" "$sdk/src/build/zuno-settings" \
  "$sdk/src/build/zuno-installer" "$sdk/src/build/zuno-greeter" "$sdk/src/build/zuno-appcenter" "$sdk/src/build/zuno-windows" "$sdk/src/build/zuno-android" "$root/usr/bin/"
install -m644 "$repo/shell/spotlight/zuno-spotlight.desktop" "$repo/shell/settings/zuno-settings.desktop" \
  "$repo/shell/installer/zuno-installer.desktop" \
  "$repo/shell/appcenter/zuno-appcenter.desktop" \
  "$repo/shell/windows/zuno-windows.desktop" "$repo/shell/android/zuno-android.desktop" "$repo/config/apps/mimeapps.list" \
  "$root/usr/share/applications/"

echo "== 3/6 Desktop session, theme and apps"
install -d "$root/etc/xdg/labwc" "$root/etc/xdg/zunoos" "$root/usr/lib/zunoos" \
  "$root/usr/share/themes" "$root/usr/share/zunoos/wallpapers" "$root/usr/share/zunoos/branding" \
  "$root/usr/share/wayland-sessions" "$root/etc/skel/.config/qt6ct" "$root/usr/local/share/applications"
install -m644 "$repo"/config/labwc/{rc.xml,menu.xml,autostart,environment} "$root/etc/xdg/labwc/"
cp -r "$repo/config/theme/ZunoOS" "$repo/config/theme/ZunoOS-Dark" "$root/usr/share/themes/"
install -m755 "$repo"/config/session/{zuno-session,zuno-wallpaper,zuno-screenshot,zuno-greeter-session,zuno-keys} "$root/usr/bin/"
# App Center: Flathub as the source of apps. Adding it needs the network;
# if that fails, the App Center offers to set it up on first use.
mkdir -p "$root/var/lib/flatpak/exports/share/applications"
install -Dm644 "$repo/config/appcenter/extras.json" "$root/usr/share/zunoos/appcenter/extras.json"   # GenOffice
install -Dm644 "$repo/config/appcenter/windows.json" "$root/usr/share/zunoos/appcenter/windows.json"   # Windows programs that usually work with Wine
install -m755 "$repo/config/android/zuno-android-setup" "$root/usr/lib/zunoos/zuno-android-setup"
install -m755 "$repo/config/users/zuno-password" "$repo/config/users/zuno-users" "$root/usr/lib/zunoos/"
install -m644 "$repo/config/users/id.zunoos.password.policy" "$repo/config/users/id.zunoos.users.policy" "$root/usr/share/polkit-1/actions/"
# Screen lock.
install -m755 "$repo/config/lock/zuno-lock" "$repo/config/lock/zuno-idle" "$root/usr/bin/"
# Backup: hourly copies of the home folder to the drive chosen in Settings.
install -m755 "$repo/config/backup/zuno-backup" "$root/usr/bin/"
install -m644 "$repo/config/backup/zuno-backup.service" "$repo/config/backup/zuno-backup.timer" "$root/usr/lib/systemd/user/"
in_root "$root" systemctl --global enable zuno-backup.timer >/dev/null 2>&1 || { mkdir -p "$root/etc/systemd/user/timers.target.wants"; ln -sf /usr/lib/systemd/user/zuno-backup.timer "$root/etc/systemd/user/timers.target.wants/zuno-backup.timer"; }
# Software Update: releases of ZUNO_UPDATE_REPO on GitHub, signed with the
# owner's update key (public part in config/update/keyring.pem).
install -m755 "$repo/config/update/zuno-system-update" "$root/usr/lib/zunoos/"
install -m644 "$repo/config/update/id.zunoos.system-update.policy" "$root/usr/share/polkit-1/actions/"
printf 'repo=%s\narch=%s\n' "${ZUNO_UPDATE_REPO:-}" "$arch" > "$root/usr/lib/zunoos/update.conf"
echo "$version" > "$root/usr/lib/zunoos/system-version"
if [ -s "$repo/config/update/keyring.pem" ]; then
  install -d "$root/usr/lib/zunoos/trust/update"
  install -m644 "$repo/config/update/keyring.pem" "$root/usr/lib/zunoos/trust/update/keyring.pem"
else
  echo "-- Software Update: no update key yet (scripts/update-signing.sh new-key); this build cannot update itself"
fi
install -Dm644 "$repo/config/android/id.zunoos.android-setup.policy" "$root/usr/share/polkit-1/actions/id.zunoos.android-setup.policy"
in_root "$root" flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo \
  || echo "WARNING: Flathub was not added; the App Center will offer to set it up" >&2
install -m755 "$repo/config/session/zuno-live-setup" "$root/usr/lib/zunoos/"
install -m644 "$repo/config/session/zuno-live-setup.service" "$root/etc/systemd/system/"
install -m644 "$repo/config/session/zunoos.desktop" "$root/usr/share/wayland-sessions/"
install -m644 "$repo/shell/dock/dock.conf" "$root/etc/xdg/zunoos/"
install -m644 "$repo/config/greetd/config.toml" "$root/etc/greetd/config.toml"
install -m755 "$repo/config/greetd/zuno-greetd-config" "$root/usr/lib/zunoos/zuno-greetd-config"
install -Dm644 "$repo/config/greetd/greetd-zunoos.conf" "$root/etc/systemd/system/greetd.service.d/zunoos.conf"
install -m644 "$repo/config/qt6ct/qt6ct.conf" "$root/etc/skel/.config/qt6ct/"
cp "$repo"/assets/wallpapers/library-v1/[0-9].jpg "$repo"/assets/wallpapers/library-v1/night-[0-9].jpg "$repo/assets/wallpapers/library-v1/pairs.conf" "$root/usr/share/zunoos/wallpapers/"
cp "$repo/assets/wallpapers/library-v1/0.jpg" "$root/usr/share/zunoos/wallpapers/default.jpg"
cp "$repo"/assets/branding/original/*.svg "$root/usr/share/zunoos/branding/"
# A checkout can be private to its owner; every user must be able to read these.
chmod -R u=rwX,go=rX "$root/usr/share/themes/ZunoOS" "$root/usr/share/themes/ZunoOS-Dark" "$root/usr/share/zunoos"
# Functional app names and ZunoOS icons, as in the app specification.
sh "$repo/config/apps/apply.sh" "$root/usr/share/applications" "$root/usr/local/share/applications" strict
python3 "$repo/assets/icons/make_icons.py" "$root/usr/share/icons/ZunoOS" >/dev/null
# Keep the icon themes that are used: Papirus (light) and Papirus-Dark.
rm -rf "$root"/usr/share/icons/{ePapirus,ePapirus-Dark,Papirus-Light}

echo "== 4/6 System identity and services"
cat > "$root/usr/lib/os-release" <<E
NAME="ZunoOS"
ID=zunoos
ID_LIKE=debian
VERSION_ID=$version
VERSION="$version"
PRETTY_NAME="ZunoOS $version"
IMAGE_VERSION=$version
E
ln -sf ../usr/lib/os-release "$root/etc/os-release"
printf 'ZunoOS %s \\n \\l\n\n' "$version" > "$root/etc/issue"
echo zunoos > "$root/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 zunoos\n::1 localhost ip6-localhost ip6-loopback\n' > "$root/etc/hosts"
echo 'LANG=C.UTF-8' > "$root/etc/default/locale"
# The languages the Installer offers (shell/installer/installer.cpp).
printf '%s UTF-8\n' en_IN en_US en_GB hi_IN te_IN ta_IN kn_IN ml_IN mr_IN bn_IN gu_IN pa_IN \
  | sed 's/ UTF-8/.UTF-8 UTF-8/' > "$root/etc/locale.gen"
in_root "$root" locale-gen >/dev/null
in_root "$root" systemctl enable greetd NetworkManager bluetooth systemd-timesyncd zuno-live-setup >/dev/null
in_root "$root" systemctl set-default graphical.target >/dev/null
# The login screen owns tty1. A text login there as well would hang up the
# terminal when it starts, which ends the desktop session that greetd started.
ln -sf /dev/null "$root/etc/systemd/system/getty@tty1.service"
# Members of sudo are administrators for polkit too (Debian default), and
# NetworkManager lets the signed-in user manage connections.
# Wi-Fi and Bluetooth stay unblocked on first boot.
mkdir -p "$root/etc/NetworkManager/conf.d"
printf '[main]\nplugins=keyfile\n' > "$root/etc/NetworkManager/conf.d/zunoos.conf"
truncate -s 0 "$root/etc/machine-id"; rm -f "$root/var/lib/dbus/machine-id"
passwd -R "$root" -l root >/dev/null

echo "== 5/6 Boot, updates, installer and initramfs"
# Installed systems: read-only image, encrypted data, A/B slots (config/boot).
install -d "$root/state" "$root/boot-state" "$root/boot/efi" "$root/usr/share/zunoos/boot" \
  "$root/usr/lib/zunoos/initramfs" "$root/etc/rauc"
install -m644 "$repo"/config/boot/{grub.cfg,grub-efi-stub.cfg} "$root/usr/share/zunoos/boot/"
install -m644 "$repo/config/boot/fstab" "$root/etc/fstab"
install -m644 "$repo/config/boot/crypttab" "$root/usr/share/zunoos/boot/crypttab"
sed "s/@ARCH@/$arch/" "$repo/config/boot/rauc-system.conf" > "$root/etc/rauc/system.conf"
install -m755 "$repo/config/boot/zuno-trial" "$root/usr/lib/zunoos/initramfs/zuno-trial"
install -m755 "$repo/config/boot/zuno-askpass" "$root/usr/lib/zunoos/initramfs/zuno-askpass"
install -m755 "$repo/config/boot/zuno-boot-ok" "$root/usr/lib/zunoos/zuno-boot-ok"
install -m644 "$repo/config/boot/zuno-boot-ok.service" "$root/etc/systemd/system/"
mkdir -p "$root/etc/systemd/system/graphical.target.wants"
ln -sf ../zuno-boot-ok.service "$root/etc/systemd/system/graphical.target.wants/zuno-boot-ok.service"
install -m755 "$repo/config/boot/initramfs-hook" "$root/etc/initramfs-tools/hooks/zunoos"
# The start screen and the graphical disk password prompt.
mkdir -p "$root/usr/share/plymouth/themes" "$root/etc/plymouth"
cp -r "$repo/config/plymouth/zunoos" "$root/usr/share/plymouth/themes/"
chmod -R u=rwX,go=rX "$root/usr/share/plymouth/themes/zunoos"
install -m644 "$repo/config/plymouth/plymouthd.conf" "$root/etc/plymouth/plymouthd.conf"
# The start screen keeps the maker's logo with Plymouth's two-step plugin. If
# this Debian has no two-step plugin, use the simpler ZunoOS screen instead of
# a theme that cannot load (which would leave a text screen).
if ! ls "$root"/usr/lib/*/plymouth/two-step.so >/dev/null 2>&1; then
  echo "WARNING: Plymouth two-step plugin missing; using the script start screen" >&2
  cp "$repo/config/plymouth/zunoos/zunoos-script.plymouth" "$root/usr/share/plymouth/themes/zunoos/zunoos.plymouth"
fi
in_root "$root" sh -c 'command -v plymouth-set-default-theme >/dev/null && plymouth-set-default-theme zunoos || true'
install -m755 "$repo/config/boot/initramfs-trial" "$root/etc/initramfs-tools/scripts/local-top/00-zuno-trial"
install -m755 "$repo/config/boot/initramfs-state" "$root/etc/initramfs-tools/scripts/init-bottom/00-zuno-state"
install -m755 "$repo/installer/zuno-install-disk" "$root/usr/sbin/zuno-install-disk"
# The boot checker applies to installed systems; a live boot has no slot.
if [ -n "${TOOLS:-}" ]; then
  install -m755 "$TOOLS/zuno-bootcheck" "$TOOLS/zuno-update" "$root/usr/lib/zunoos/"
  install -d "$root/usr/lib/zunoos/trust/update"
  [ -s "$repo/config/update/keyring.pem" ] || install -m644 "$TOOLS"/trust/update/*.pem "$root/usr/lib/zunoos/trust/update/"
  install -m755 "$repo/config/installer/initramfs-bootcheck-hook" "$root/etc/initramfs-tools/hooks/zuno-bootcheck"
  install -m755 "$repo/config/installer/initramfs-bootcheck-premount" "$root/etc/initramfs-tools/scripts/local-premount/00-zuno-bootcheck"
fi
printf 'COMPRESS=zstd\nMODULES=most\n' > "$root/etc/initramfs-tools/conf.d/zunoos"
# Include cryptsetup even though the data partition does not exist at build time.
mkdir -p "$root/etc/cryptsetup-initramfs"
echo 'CRYPTSETUP=y' > "$root/etc/cryptsetup-initramfs/conf-hook"
in_root "$root" update-initramfs -u -k all >/dev/null
for m in dev/pts dev proc sys; do umount -l "$root/$m"; done
set -- "$root"/boot/vmlinuz-*;   [ $# = 1 ] || { echo "expected one kernel" >&2; exit 1; }; cp "$1" "$out/vmlinuz"
set -- "$root"/boot/initrd.img-*; [ $# = 1 ] || { echo "expected one initramfs" >&2; exit 1; }; cp "$1" "$out/initrd.img"
# GRUB starts the kernel and initramfs from inside each system slot.
ln -f "$root"/boot/vmlinuz-* "$root/boot/zuno-vmlinuz"
ln -f "$root"/boot/initrd.img-* "$root/boot/zuno-initrd"
chroot "$root" sh -c 'lsinitramfs /boot/initrd.img-*' | grep 'scripts/live' >/dev/null || { echo "initramfs lacks live-boot" >&2; exit 1; }
# GRUB for the ZunoOS USB, with its menu built in (config/boot/usb-grub.cfg).
mkdir -p "$work/usb"
case "$arch" in amd64) usb_efi=x86_64-efi usb_boot=BOOTX64.EFI ;; arm64) usb_efi=arm64-efi usb_boot=BOOTAA64.EFI ;; esac
cp "$repo/config/boot/usb-grub.cfg" "$root/tmp/zuno-usb-grub.cfg"
chroot "$root" grub-mkstandalone -O "$usb_efi" -o /tmp/zuno-usb.efi "boot/grub/grub.cfg=/tmp/zuno-usb-grub.cfg" ||
  echo "WARNING: GRUB for the USB could not be made" >&2
[ -s "$root/tmp/zuno-usb.efi" ] && mv "$root/tmp/zuno-usb.efi" "$work/usb/$usb_boot"
rm -f "$root/tmp/zuno-usb-grub.cfg" "$root/tmp/zuno-usb.efi"

# The ZunoOS USB: a GPT disk with one FAT32 partition that any UEFI PC (or
# ARM64 UEFI machine) starts: GRUB, the kernel, the initramfs and the live
# system. Write usb.img to a USB stick to try or install ZunoOS.
usb_img() {
  local efi boot_name fat size_mb
  case "$arch" in amd64) efi=x86_64-efi boot_name=BOOTX64.EFI ;; arm64) efi=arm64-efi boot_name=BOOTAA64.EFI ;; esac
  for t in mkfs.vfat mcopy mmd sfdisk; do
    command -v $t >/dev/null || { echo "WARNING: $t missing (dosfstools, mtools, fdisk); no usb.img" >&2; return 0; }
  done
  [ -s "$work/usb/$boot_name" ] || { echo "WARNING: no GRUB for the USB; no usb.img" >&2; return 0; }
  fat=$work/usb/fat.img
  size_mb=$(( ($(stat -c %s "$out/root.sqfs") + $(stat -c %s "$out/vmlinuz") + $(stat -c %s "$out/initrd.img")) / 1048576 + 96 ))
  rm -f "$fat"; truncate -s "${size_mb}M" "$fat"
  mkfs.vfat -F 32 -n ZUNOUSB -i 5a554e4f "$fat" >/dev/null
  mmd -i "$fat" ::/EFI ::/EFI/BOOT ::/live
  mcopy -i "$fat" "$work/usb/$boot_name" "::/EFI/BOOT/$boot_name"
  mcopy -i "$fat" "$out/vmlinuz" ::/live/vmlinuz
  mcopy -i "$fat" "$out/initrd.img" ::/live/initrd.img
  mcopy -i "$fat" "$out/root.sqfs" ::/live/filesystem.squashfs
  # 1 MiB before the partition, 1 MiB after it for the backup GPT.
  rm -f "$out/usb.img"; truncate -s $(( size_mb + 2 ))M "$out/usb.img"
  printf 'label: gpt\nlabel-id: 5A554E4F-0000-4000-8000-555342000001\nstart=2048, size=%s, type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B, name="ZunoOS", uuid=5A554E4F-0000-4000-8000-555342000002\n' \
    $(( size_mb * 2048 )) | sfdisk -q "$out/usb.img"
  dd if="$fat" of="$out/usb.img" bs=1M seek=1 conv=notrunc status=none
  rm -f "$fat"
}

echo "== 6/6 Images"
chroot "$root" dpkg-query -W -f='${Package}\t${Version}\t${Architecture}\n' > "$out/packages.tsv"
rm -rf "$root"/var/cache/apt/archives/*.deb "$root"/var/lib/apt/lists/* "$root"/var/log/*
find "$root" -xdev -newermt "@$SOURCE_DATE_EPOCH" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
# gzip: GRUB reads the kernel straight from this image, and its squashfs
# reader has no zstd. The block size stays at GRUB's 128 KiB default.
mksquashfs "$root" "$out/root.sqfs" -comp gzip -Xcompression-level 9 -b 131072 -noappend -no-progress >/dev/null   # timestamps from SOURCE_DATE_EPOCH
mkdir -p "$work/live/live"
ln "$out/root.sqfs" "$work/live/live/filesystem.squashfs" 2>/dev/null || cp "$out/root.sqfs" "$work/live/live/filesystem.squashfs"
size=$(( $(stat -c %s "$out/root.sqfs") / 1048576 + 64 ))
mke2fs -q -t ext4 -L ZUNOLIVE -d "$work/live" "$out/live.img" "${size}M"
# A system slot is 3 GiB; the boot checker wants whole 4 KiB blocks.
size=$(stat -c %s "$out/root.sqfs")
[ "$size" -le $((3 * 1024 ** 3)) ] || { echo "system image larger than a 3 GiB slot" >&2; exit 1; }
[ $((size % 4096)) = 0 ] || truncate -s $(( (size / 4096 + 1) * 4096 )) "$out/root.sqfs"
usb_img
(cd "$out" && sha256sum root.sqfs vmlinuz initrd.img live.img packages.tsv $( [ -f usb.img ] && echo usb.img ) > SHA256SUMS)
echo "BUILD_OK arch=$arch version=$version root=$(stat -c %s "$out/root.sqfs") packages=$(wc -l < "$out/packages.tsv")"
