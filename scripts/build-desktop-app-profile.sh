#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in
    amd64) donor=/dev/vdb1; digest=38fefd9aa717d3be801c7942e9d48fcc38ae1ba87169fe123d4fe9ba7b3b37e5 ;;
    arm64) donor=/dev/vdc; digest=797677e1c4b39ea8e923a827aa1488494f668de7a940a23f8e739f94008145b8 ;;
    *) exit 64 ;;
esac
out=/alpha/$arch
mkdir -p "$out"
work=$(mktemp -d)
mount -t tmpfs -o size=3400M tmpfs "$work"
base=$work/base
old=$work/old
mkdir "$base" "$old"
trap 'umount -R "$work"; rmdir "$work"' EXIT
root=/mnt/previous/$arch/managed-alpha.squashfs
printf '%s  %s\n' "$digest" "$root" | sha256sum -c -
mount -t squashfs -o ro,loop "$root" "$base"
mount -o ro,noload "$donor" "$old"
{
    cat "$base/etc/os-release"
    cat "$base/etc/fstab"
    ls -lad "$base"/var/lib/zuno* "$base"/state* || :
    ls "$base"/usr/lib/modules || :
    find "$base"/usr/lib/modules -iname '*binder*' || :
    ls "$base"/etc/systemd/system | grep -E 'state|session|compat|control|app' || :
    ls "$base"/usr/lib/zunoos | grep -E 'compat|control|app|session' || :
    grep -E '^zuno|:985:' "$base"/etc/passwd
    grep -E '^zuno|:985:' "$base"/etc/group
    dpkg-query --admindir="$old/var/lib/dpkg" -W -f='${Package}\t${Version}\n' | grep wine
    du -sh "$old"/usr/lib/*/wine
} > "$out/base-inventory.txt"
repo=/mnt/zuno
pack=$work/pack
merged=$work/merged
mkdir -p "$pack/usr/lib/extension-release.d" "$merged" "$work/upper" "$work/owork"
if ! test -s "$out/windows.squashfs"; then
python3 "$repo/scripts/assemble-windows-pack.py" "$old" "$base" "$pack" "$out/windows-packages.json"
printf 'ID=zunoos\nVERSION_ID=0.1.0\n' > "$pack/usr/lib/extension-release.d/extension-release.zuno-windows-pack"
mkdir -p "$pack/usr/share/zunoos/compat"
cp -a "$old/usr/share/zunoos/compat/notepad" "$pack/usr/share/zunoos/compat/"
( cd "$pack/usr/share/zunoos/compat/notepad"; sed 's/\t/  /' manifest.tsv | sha256sum --quiet -c - )
mksquashfs "$pack" "$out/windows.tmp" -comp gzip -processors 2 -noappend -no-progress >/dev/null
mv "$out/windows.tmp" "$out/windows.squashfs"
fi
mount -t overlay overlay -o "lowerdir=$base,upperdir=$work/upper,workdir=$work/owork" "$merged"
test -z "$(awk -F: '$3==985 {print}' "$merged/etc/passwd" "$merged/etc/group")"
chroot "$merged" groupadd -g 985 zuno-notepad
chroot "$merged" useradd -u 985 -g 985 -M -d /var/lib/zuno-notepad -s /usr/sbin/nologin zuno-notepad
sdk=/var/tmp/zuno-compiler.m4-$arch
cp -R "$repo/compatibility" "$sdk/src-desktop-app-profile"
chroot "$sdk" sh -ec 'cd /src-desktop-app-profile && cargo build --release --offline --locked'
install -m755 "$sdk/src-desktop-app-profile/target/release/zuno-compat" "$merged/usr/lib/zunoos/"
cp -R "$repo/controls" "$sdk/src-desktop-profile-controls"
chroot "$sdk" sh -ec 'cd /src-desktop-profile-controls && cargo test --offline --locked && cargo build --release --offline --locked'
install -m755 "$sdk/src-desktop-profile-controls/target/release/zuno-controls" "$merged/usr/lib/zunoos/"
units=$merged/etc/systemd/system
install -m644 "$repo/config/compatibility/zuno-notepad@.service" "$units/"
mkdir -p "$units/zuno-notepad@.service.d" "$merged/var/lib/zuno-notepad" "$merged/usr/lib/tmpfiles.d"
install -m644 "$repo/config/app-profiles/notepad.conf" "$units/zuno-notepad@.service.d/profile.conf"
install -m644 "$repo/config/app-profiles/zuno-windows-pack.service" "$units/"
install -m755 "$repo/config/app-profiles/mount-app-pack" "$merged/usr/lib/zunoos/"
if test -s "$out/android.squashfs"; then
    install -m644 "$repo/config/app-profiles/zuno-android-pack.service" "$repo/config/app-profiles/zuno-android-settings.service" "$units/"
    install -m755 "$repo/config/app-profiles/start-android-settings" "$merged/usr/lib/zunoos/"
    mkdir -p "$merged/var/lib/waydroid"
    printf '%s %s\n' "$(sha256sum "$out/android.squashfs" | cut -d' ' -f1)" "$(stat -c %s "$out/android.squashfs")" > "$merged/usr/lib/zunoos/android-pack.pin"
    cp -R "$repo/hardware-native" "$sdk/src-desktop-app-ui"
    chroot "$sdk" sh -ec 'cd /src-desktop-app-ui && sh build.sh . /out-desktop-app-ui'
    install -m755 "$sdk/out-desktop-app-ui/zuno-settings" "$merged/usr/lib/zunoos/zuno-shell"
fi
printf 'd /state/zuno-notepad 0700 985 985 -\nd /state/compat-media 0700 root root -\nd /state/zuno-android 0711 root root -\n' > "$merged/usr/lib/tmpfiles.d/zuno-compat.conf"
printf '%s %s\n' "$(sha256sum "$out/windows.squashfs" | cut -d' ' -f1)" "$(stat -c %s "$out/windows.squashfs")" > "$merged/usr/lib/zunoos/windows-pack.pin"
cp "$out/android-kernel/vmlinuz" "$merged/boot/vmlinuz-7.3.4-zuno-m12"
ln -f "$merged/boot/vmlinuz-7.3.4-zuno-m12" "$merged/boot/zuno-vmlinuz"
cmp "$out/android-kernel/vmlinuz" "$merged/boot/zuno-vmlinuz"
mksquashfs "$merged" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mv "$out/root.tmp" "$out/root.squashfs"
sha256sum "$out/root.squashfs" "$out/windows.squashfs" > "$out/candidate.sha256"
echo "APP_PROFILE_BUILT $arch"
