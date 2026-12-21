#!/bin/bash
# Offline compiler VM. Only its new named engineering child is writable.
set -euo pipefail
arch=$1
mountpoint -q /dev || mount -t devtmpfs dev /dev
modprobe loop
mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
if [[ ! -e /proc/sys/fs/binfmt_misc/qemu-x86_64 ]]; then
  cat /usr/lib/binfmt.d/qemu-x86_64.conf >/proc/sys/fs/binfmt_misc/register
fi
test "$(cat /sys/block/vdb/serial)" = desktop-trial
part=/dev/vdb4
test "$(blkid -s PARTLABEL -o value "$part")" = ZUNO_ROOT_A
sdk=/var/tmp/zuno-compiler.m4-$arch
job=/desktop-update-build
mkdir "$sdk$job"
cp -R /src/hardware-native "$sdk$job/shell"
mkdir "$sdk$job/updater"
cp -R /src/updates-c1-r1/{.cargo,Cargo.toml,Cargo.lock,src} "$sdk$job/updater/"
mkdir "$sdk$job/controls"
cp -R /src/controls/{Cargo.toml,Cargo.lock,src} "$sdk$job/controls/"
mount --bind /dev "$sdk/dev"
mount -t proc proc "$sdk/proc"
chroot "$sdk" sh -ec 'cd /desktop-update-build/updater && cargo test --locked --offline && cargo build --release --locked --offline'
chroot "$sdk" sh -ec 'cd /desktop-update-build/controls && cargo test --locked --offline && cargo build --release --locked --offline'
chroot "$sdk" sh -ec 'cd /desktop-update-build/shell && sh build.sh . /desktop-update-build/bin'
w=$(mktemp -d)
mkdir "$w"/{lower,upper,work,root}
mount -t squashfs -o ro "$part" "$w/lower"
test "$(cat "$w/lower/usr/lib/zunoos/system-version")" = 1.3.10
chmod --reference="$w/lower" "$w/upper"
mount -t overlay overlay -o "lowerdir=$w/lower,upperdir=$w/upper,workdir=$w/work" "$w/root"
lib="$w/root/usr/lib/zunoos"
stat -c 'BEFORE %n %s' "$lib/zuno-shell" "$lib/zuno-controls"
install -m755 "$sdk$job/bin/zuno-settings" "$lib/zuno-shell"
install -m755 "$sdk$job/controls/target/release/zuno-controls" "$lib/zuno-controls"
sh /src/scripts/install-slot-updater.sh "$w/root" "$sdk$job/updater/target/release/zuno-update"
install -m644 /src/config/desktop-update/* "$w/root/etc/systemd/system/"
stat -c 'AFTER %n %s' "$lib/zuno-shell" "$lib/zuno-controls" "$w/root"/etc/systemd/system/{state-inbox.mount,zuno-desktop-update@.service}
cat "$w/root/etc/fstab"
mksquashfs "$w/root" /out/trial.squashfs -comp gzip -Xcompression-level 1 -processors 3 -noappend -no-progress >/dev/null
umount "$w/root" "$w/lower"
size=$(stat -c %s /out/trial.squashfs)
test "$size" -lt "$(blockdev --getsize64 "$part")"
dd if=/out/trial.squashfs of="$part" bs=4M conv=notrunc,fsync status=none
cmp -n "$size" /out/trial.squashfs "$part"
unsquashfs -cat /out/trial.squashfs usr/lib/zunoos/zuno-update | cmp - "$sdk$job/updater/target/release/zuno-update"
sha256sum /out/trial.squashfs
echo DESKTOP_TRIAL_WRITTEN
