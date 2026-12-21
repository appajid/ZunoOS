#!/bin/sh
# Synthetic offline installation fixture only; never used on physical disks.
set -eu
trap 'code=$?;echo M12_INSTALL_FIXTURE_EXIT=$code;sync;mount -o remount,ro /||:;poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mkdir -p /run;mount -t tmpfs -o mode=0755,size=96M tmpfs /run
mkdir -p '/Volumes/Macintosh HD2/ZunoOS'
mount -t 9p -o trans=virtio,version=9p2000.L m12storage '/Volumes/Macintosh HD2/ZunoOS'
arch=$(cat /etc/zunoos-m12-arch)
d='/Volumes/Macintosh HD2/ZunoOS/build/'$(cat /etc/zunoos-m12-profile)
source=$d/install-template.img
hash=$(cut -d' ' -f1 "$d/base-image.sha256")
printf 'M12UserUnlockPassword' > /run/user-key
printf 'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef' > /run/recovery-key
printf 'M12LoginPassword42' > /run/login-key
chmod 600 /run/*-key
for tool in grub-install tune2fs mkfs.ext4 cryptsetup losetup mount umount sha256sum tar chpasswd dd df;do command -v "$tool" >/dev/null || { echo M12_MISSING_TOOL=$tool;exit 1; };done
modprobe -a loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
echo M12_LIVE_PREFLIGHT_PASS
bin=/usr/lib/zunoos/zuno-install
# Guard tests must leave no destination, including failed source identity.
for kind in cancel digest arch;do
 target=$d/refused-$kind.img
 test ! -e "$target"
 case "$kind" in
 cancel) if "$bin" install "$source" "$target" "$arch" "$hash" --cancelled;then exit 1;fi;;
 digest) if "$bin" install "$source" "$target" "$arch" "0000000000000000000000000000000000000000000000000000000000000000" --erase-new-virtual-disk;then exit 1;fi;;
 arch) other=amd64;[ "$arch" != amd64 ]||other=arm64;if "$bin" install "$source" "$target" "$other" "$hash" --erase-new-virtual-disk;then exit 1;fi;;
 esac
 test ! -e "$target";echo M12_INSTALL_GUARD_PASS=$kind
done
printf 'preserve existing bytes\n' > "$d/existing.img"
ln -s existing.img "$d/symlink.img"
for name in existing symlink;do
 if "$bin" install "$source" "$d/$name.img" "$arch" "$hash" --erase-new-virtual-disk;then exit 1;fi
 test "$(cat "$d/existing.img")" = 'preserve existing bytes';echo M12_INSTALL_GUARD_PASS=$name
done
printf 'short\n' > "$d/undersized-template.img"
if "$bin" install "$d/undersized-template.img" "$d/refused-short.img" "$arch" "$hash" --erase-new-virtual-disk;then exit 1;fi
test ! -e "$d/refused-short.img";echo M12_INSTALL_GUARD_PASS=undersized
if "$bin" install "$source" "$d/refused-credentials.img" "$arch" "$hash" --erase-new-virtual-disk;then exit 1;fi
test ! -e "$d/refused-credentials.img";echo M12_INSTALL_GUARD_PASS=credentials
for name in installed identity-repeat;do
 "$bin" install "$source" "$d/$name.img" "$arch" "$hash" --erase-new-virtual-disk 3</run/user-key 4</run/recovery-key 5</run/login-key
done
echo M12_INSTALL_FIXTURE_PASS
sync;mount -o remount,ro /;poweroff -f
