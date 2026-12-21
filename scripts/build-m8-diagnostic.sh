#!/bin/sh
# Experimental ThinkPad diagnostic media; never writes a physical device.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
mode=${1:-}
if [ "$mode" = compile ];then
 arch=${2:-};case "$arch" in amd64|arm64) ;; *) exit 2;;esac
 sdk=/var/tmp/zuno-compiler.m4-$arch
 [ -d "$sdk" ] && [ ! -L "$sdk" ] || exit 1
 rm -rf "$sdk/src-hardware-native"
 cp -a "$repo/hardware-native" "$sdk/src-hardware-native"
 chroot "$sdk" sh /src-hardware-native/build.sh /src-hardware-native /out-m8
 mkdir -p "$repo/build/m8-$arch"
 cp "$sdk/out-m8/zuno-settings" "$sdk/out-m8/shell-probe" "$sdk/out-m8/zuno-keytrace" "$repo/build/m8-$arch/"
 for project in controls wifi-recovery;do
  rm -rf "$sdk/src-$project";cp -a "$repo/$project" "$sdk/src-$project"
  chroot "$sdk" cargo test --offline --manifest-path "/src-$project/Cargo.toml"
  chroot "$sdk" cargo build --release --offline --manifest-path "/src-$project/Cargo.toml"
 done
 cp "$sdk/src-controls/target/release/zuno-controls" "$sdk/src-wifi-recovery/target/release/zuno-wifi-recovery" "$repo/build/m8-$arch/"
 (cd "$repo" && find hardware-native -type f ! -path '*/__pycache__/*' -print0 | sort -z | xargs -0 sha256sum) > "$repo/build/m8-$arch/compiler-source-inputs.sha256"
 exit 0
fi
[ "$mode" = image ] && [ "$#" = 4 ] || { echo 'usage: build-m8-diagnostic.sh image VERIFIED_M6_DIR FRESH_OUT GRUB_SDK' >&2;exit 2; }
arch=${ZUNO_ARCH:-amd64}
base=$(realpath "$2");out=$3;sdk=$(realpath "$4")
[ ! -e "$out" ] || exit 1
(cd "$base" && sha256sum -c SHA256SUMS)
[ -f "$repo/build/m8-$arch/zuno-settings" ] || exit 1
[ "$arch" != amd64 ] || [ -x "$sdk/usr/sbin/grub-install" ] || exit 1
mkdir -p "$out";out=$(realpath "$out")
cp --reflink=auto --sparse=always "$base/rootfs.ext4" "$out/rootfs.ext4"
truncate -s 3072M "$out/rootfs.ext4"
e2fsck -fp "$out/rootfs.ext4" || [ "$?" = 1 ]
resize2fs "$out/rootfs.ext4"
tune2fs -U random "$out/rootfs.ext4"
arch=${ZUNO_ARCH:-amd64}
case "$arch" in amd64|arm64) ;; *) exit 2;; esac
root_uuid=$(blkid -s UUID -o value "$out/rootfs.ext4")
root=$(mktemp -d /var/tmp/zuno-m8-root.XXXXXX)
loop=
cleanup(){
 for m in "$sdk/m8-target" "$sdk/dev" "$sdk/proc" "$sdk/sys" "$root/dev" "$root/proc" "$root";do mountpoint -q "$m" && umount "$m" || :;done
 [ -z "$loop" ] || losetup -d "$loop"
 rmdir "$root" || :
}
trap cleanup EXIT
mount -o loop "$out/rootfs.ext4" "$root"
mount -t proc proc "$root/proc";mount --bind /dev "$root/dev"
cp /etc/resolv.conf "$root/etc/resolv.conf"
printf 'deb https://snapshot.debian.org/archive/debian/20261103T000000Z/ trixie main non-free-firmware\n' > "$root/etc/apt/sources.list"
chroot "$root" apt-get -o APT::Update::Error-Mode=any update
chroot "$root" apt-get install -y --no-install-recommends firmware-iwlwifi firmware-realtek wireless-regdb wpasupplicant iw rfkill iproute2 systemd-resolved alsa-utils pciutils usbutils curl kbd
if [ "${ZUNO_WINDOWS:-0}" = 1 ];then
 [ "$arch" = amd64 ] || exit 2
 chroot "$root" apt-get install -y --no-install-recommends wine64 fonts-wine
 chroot "$root" useradd --system --uid 992 --user-group --no-create-home --shell /usr/sbin/nologin zuno-windows
 mkdir -p "$root/usr/share/zunoos/windows"
 (cd "$repo/cache/m7" && printf '%s\n' '9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec  7z2606-x64.exe' | sha256sum -c -)
 cp "$repo/cache/m7/7z2606-x64.exe" "$root/usr/share/zunoos/windows/"
 install -m755 "$repo/scripts/windows-desktop.sh" "$root/usr/lib/zunoos/windows-desktop"
 cp "$repo/config/hardware/zuno-windows@.service" "$root/etc/systemd/system/"
fi
chroot "$root" apt-get clean
rm -f "$root/etc/systemd/system/multi-user.target.wants/wpa_supplicant.service"
find "$root/var/lib/apt/lists" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings;do install -m755 "$repo/build/m8-$arch/zuno-settings" "$root/$f";done
install -m755 "$repo/build/m8-$arch/zuno-keytrace" "$root/usr/lib/zunoos/zuno-keytrace"
install -m755 "$repo/build/m8-$arch/zuno-controls" "$root/usr/lib/zunoos/zuno-controls"
install -m755 "$repo/build/m8-$arch/zuno-wifi-recovery" "$root/usr/lib/zunoos/zuno-wifi-recovery"
cp "$repo/config/hardware/zuno-wifi-sleep.service" "$repo/config/hardware/zuno-resume.service" "$root/etc/systemd/system/"
mkdir -p "$root/etc/systemd/system/sleep.target.wants"
ln -sf ../zuno-wifi-sleep.service "$root/etc/systemd/system/sleep.target.wants/zuno-wifi-sleep.service"
cp "$repo/config/hardware/zuno-controls.socket" "$repo/config/hardware/zuno-controls.service" "$repo/config/hardware/zuno-wifi.service" "$root/etc/systemd/system/"
mkdir -p "$root/etc/systemd/system/sockets.target.wants"
ln -s ../zuno-controls.socket "$root/etc/systemd/system/sockets.target.wants/zuno-controls.socket"
mkdir -p "$root/var/lib/zuno-user"
printf 'Welcome to your ZunoOS workspace.\n' > "$root/var/lib/zuno-user/Welcome.txt"
chroot "$root" chown -R zuno:zuno /var/lib/zuno-user
chmod 700 "$root/var/lib/zuno-user"
sha=$(sha256sum "$root/usr/share/zuno/sample-bundle/zuno-settings");sha=${sha%% *}
sed -i "s/^sha256=.*/sha256=$sha/" "$root/usr/share/zuno/sample-bundle/manifest"
cp "$repo/config/hardware/thinkpad-e530/weston.ini" "$root/etc/xdg/weston/weston.ini"
cp "$repo/config/hardware/thinkpad-e530/session.service" "$root/etc/systemd/system/zuno-session.service"
if [ "$arch" = amd64 ];then cp "$repo/config/hardware/thinkpad-e530/modules.conf" "$root/etc/modules-load.d/zuno-graphics.conf";else printf 'virtio_gpu\nevdev\nusbhid\n' > "$root/etc/modules-load.d/zuno-graphics.conf";fi
printf 'SUBSYSTEM=="drm", KERNEL=="card[0-9]*", TAG+="systemd"\n' > "$root/etc/udev/rules.d/70-zuno-graphics.rules"
for name in drm-wait collect menu save audio-test;do install -m755 "$repo/scripts/hardware-$name.sh" "$root/usr/lib/zunoos/hardware-$name";done
mkdir -p "$root/usr/share/zunoos/hardware" "$root/etc/systemd/network"
cp "$repo/config/hardware/thinkpad-e530.json" "$root/usr/share/zunoos/hardware/profile.json"
cp "$repo/assets/hardware/network-test.sha256" "$root/usr/share/zunoos/hardware/"
cp "$repo/config/hardware/thinkpad-e530/network.network" "$root/etc/systemd/network/80-zuno-hardware.network"
for name in menu collect;do
 cp "$repo/config/hardware/thinkpad-e530/$name.service" "$root/etc/systemd/system/zuno-hardware-$name.service"
 ln -s ../zuno-hardware-$name.service "$root/etc/systemd/system/multi-user.target.wants/zuno-hardware-$name.service"
done
mkdir -p "$root/etc/systemd/logind.conf.d"
printf '[Login]\nHandleLidSwitch=ignore\nHandleSuspendKey=ignore\nHandleHibernateKey=ignore\n' > "$root/etc/systemd/logind.conf.d/m8-supervised-sleep.conf"
ln -sf /dev/null "$root/etc/systemd/system/getty@tty2.service"
ln -s /usr/lib/systemd/system/systemd-networkd.service "$root/etc/systemd/system/multi-user.target.wants/systemd-networkd.service"
ln -s /usr/lib/systemd/system/systemd-resolved.service "$root/etc/systemd/system/multi-user.target.wants/systemd-resolved.service"
rm -f "$root/etc/resolv.conf";ln -s /run/systemd/resolve/stub-resolv.conf "$root/etc/resolv.conf"
printf 'experimental-test-media-only\n' > "$root/etc/zunoos-m8-diagnostic"
# Remove the QEMU-specific collector and timer; physical diagnostics are separate.
rm -f "$root/etc/systemd/system/timers.target.wants/zunoos-boot-evidence.timer"
printf 'UUID=%s / ext4 defaults,noatime 0 1\nLABEL=ZUNOEVID /mnt/zuno-evidence vfat noauto,nosuid,nodev,noexec,umask=0077 0 0\n' "$root_uuid" > "$root/etc/fstab"
mkdir -p "$root/mnt/zuno-evidence"
printf 'EXPERIMENTAL ZunoOS M8 diagnostic media. Not hardware-certified.\nCtrl+Alt+F2 opens a fixed local diagnostic menu.\n' > "$root/etc/issue"
sed -i 's/ZunoOS desktop shell preview/ZunoOS M8 experimental hardware diagnostic/' "$root/etc/os-release"
chroot "$root" update-initramfs -u -k all
chroot "$root" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\n' > "$out/packages.tsv"
set -- "$root"/boot/initrd.img-*
[ "$#" = 1 ]
chroot "$root" lsinitramfs "/boot/${1##*/}" > "$out/initramfs-files.txt"
for driver in usb-storage xhci-hcd ehci-hcd;do grep -q "$driver" "$out/initramfs-files.txt" || { echo "missing USB boot module $driver" >&2;exit 1; };done
cp "$base/build.env" "$out/build.env"
printf 'ZUNO_HARDWARE_PROFILE=thinkpad-e530-3259t2q-experimental\nZUNO_HARDWARE_COMPONENTS="main non-free-firmware"\n' >> "$out/build.env"
cp "$base/SHA256SUMS" "$out/base-SHA256SUMS"
cp "$root/boot/$(basename "$1")" "$out/initrd.img"
set -- "$root"/boot/vmlinuz-*;[ "$#" = 1 ];cp "$1" "$out/vmlinuz"
umount "$root/dev" "$root/proc";umount "$root"
e2fsck -fn "$out/rootfs.ext4"
if [ "$arch" = arm64 ];then
 truncate -s 512M "$out/evidence.vfat";mkfs.vfat -F32 -n ZUNOEVID "$out/evidence.vfat"
 (cd "$repo" && find hardware-native controls wifi-recovery config/hardware assets/hardware -type f ! -path '*/target/*' -print0 | sort -z | xargs -0 sha256sum;sha256sum scripts/build-m8-diagnostic.sh scripts/hardware-*.sh) > "$out/source-inputs.sha256"
 (cd "$out" && sha256sum rootfs.ext4 evidence.vfat vmlinuz initrd.img packages.tsv build.env > SHA256SUMS)
 echo 'DESKTOP_NEXT_ARM64_VM_IMAGE_BUILT physical support unverified'
 exit 0
fi
truncate -s 4096M "$out/zunoos-m8-thinkpad-bios.img"
printf 'label: dos\nunit: sectors\n\nstart=2048,size=6291456,type=83,bootable\nstart=6293504,size=1048576,type=c\n' | sfdisk "$out/zunoos-m8-thinkpad-bios.img"
dd if="$out/rootfs.ext4" of="$out/zunoos-m8-thinkpad-bios.img" bs=1M seek=1 conv=notrunc,sparse status=progress
loop=$(losetup --find --show --partscan "$out/zunoos-m8-thinkpad-bios.img")
[ -b "${loop}p1" ] && [ -b "${loop}p2" ] || exit 1
mkfs.vfat -F32 -n ZUNOEVID "${loop}p2"
mount "${loop}p1" "$root"
mkdir -p "$sdk/m8-target" "$sdk/proc"
mount --bind "$root" "$sdk/m8-target"
mount --bind /dev "$sdk/dev"
mount -t proc proc "$sdk/proc"
mount --bind /sys "$sdk/sys"
chroot "$sdk" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\n' grub-pc-bin grub2-common grub-common > "$out/grub-packages.tsv"
mkdir -p "$root/usr/share/doc/zuno-grub"
cp "$sdk/usr/share/doc/grub-pc-bin/copyright" "$root/usr/share/doc/zuno-grub/copyright"
chroot "$sdk" grub-install --target=i386-pc --boot-directory=/m8-target/boot --no-floppy "$loop"
set -- "$root"/boot/vmlinuz-*;[ "$#" = 1 ];kernel=${1##*/}
set -- "$root"/boot/initrd.img-*;[ "$#" = 1 ];initrd=${1##*/}
cat > "$root/boot/grub/grub.cfg" <<CFG
set timeout=8
set default=0
terminal_output console
menuentry 'ZunoOS Desktop Preview (experimental USB)' {
 search --no-floppy --fs-uuid --set=root $root_uuid
 linux /boot/$kernel root=UUID=$root_uuid rw console=tty0 console=ttyS0,115200n8 loglevel=4
 initrd /boot/$initrd
}
CFG
umount "$sdk/m8-target" "$sdk/dev" "$sdk/proc" "$sdk/sys";umount "$root"
losetup -d "$loop";loop=
rm "$out/rootfs.ext4"
(cd "$repo" && find hardware-native controls wifi-recovery config/hardware assets/hardware -type f ! -path '*/target/*' ! -path '*/__pycache__/*' -print0 | sort -z | xargs -0 sha256sum;sha256sum scripts/build-m8-diagnostic.sh scripts/hardware-*.sh) > "$out/source-inputs.sha256"
cp "$repo/build/m8-$arch/compiler-source-inputs.sha256" "$out/"
sfdisk -d "$out/zunoos-m8-thinkpad-bios.img" > "$out/partition-table.txt"
(cd "$out" && sha256sum zunoos-m8-thinkpad-bios.img packages.tsv build.env source-inputs.sha256 > SHA256SUMS)
cleanup;trap - EXIT
printf 'M8_EXPERIMENTAL_BIOS_IMAGE_BUILT; physical behavior unverified\n'
