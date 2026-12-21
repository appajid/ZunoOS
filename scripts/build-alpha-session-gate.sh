#!/bin/bash
set -euo pipefail
umask 077
arch=$1
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
repo=/mnt/zuno
sdk="/var/tmp/zuno-compiler.m4-$arch"
out="/alpha/$arch"
mkdir "$out"

scratch=$(mktemp -d)
sdk_work=$(mktemp -d "$sdk/alpha-session-XXXXXX")
cleanup() {
    mountpoint -q "$scratch" && umount "$scratch"
    rmdir "$scratch"
}
trap cleanup EXIT
mount -t tmpfs -o size=2600M tmpfs "$scratch"
input="/mnt/previous/$arch/managed-alpha.squashfs"
root="$scratch/root"
unsquashfs -no-progress -processors 2 -d "$root" "$input" >/dev/null

cp -a "$sdk/src-weston-a22-r2" "$sdk_work/weston"
cp -a "$repo/hardware-native" "$sdk_work/desktop"
install -m644 "$repo/auth/sleep-guard.cpp" "$sdk_work/sleep-guard.cpp"
baseline="$root/usr/lib/zunoos"
cmp "$sdk/out-weston-a22-r2/desktop-shell.so" "$baseline/compositor/desktop-shell.so"
cmp "$sdk/out-a22-r7/zuno-settings" "$baseline/zuno-shell"
diff -qr -x session.cpp "$sdk/src-a22-r7/hardware-native" "$sdk_work/desktop"
python3 "$repo/compositor/patch-sleep-guard.py" "$sdk_work/weston"

name=${sdk_work##*/}
chroot "$sdk" /bin/sh -eu -c '
    cd "/$1"
    cd weston
    cc -shared -fPIC -Os -Wall -Wextra -Wno-unused-parameter \
        -Wl,-z,max-page-size=4096,-z,separate-code \
        -I. -Idesktop-shell desktop-shell/shell.c desktop-shell/input-panel.c \
        desktop-shell/desktop-protocol.c desktop-shell/input-protocol.c \
        -o ../desktop-shell.so $(pkg-config --cflags --libs weston libweston-14) -lm
    cd ..
    sh desktop/build.sh desktop output
    c++ -std=c++20 -Os -Wall -Wextra -Werror \
        -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack \
        sleep-guard.cpp -o zuno-sleep-guard
    strip desktop-shell.so zuno-sleep-guard
' sh "$name"
cmp "$sdk_work/output/libzuno-accessibility.so" "$baseline/libzuno-accessibility.so"
install -m755 "$sdk_work/desktop-shell.so" "$baseline/compositor/desktop-shell.so"
install -m755 "$sdk_work/output/zuno-settings" "$baseline/zuno-shell"
install -m755 "$sdk_work/zuno-sleep-guard" "$baseline/zuno-sleep-guard"
units="$root/etc/systemd/system"
install -m644 "$repo/config/session-lifecycle/sleep-guard.service" "$units/zuno-sleep-guard.service"
mkdir -p "$units/sleep.target.requires"
ln -s ../zuno-sleep-guard.service "$units/sleep.target.requires/zuno-sleep-guard.service"
mksquashfs "$root" "$out/root.squashfs" -comp gzip -Xcompression-level 1 -b 131072 \
    -processors 2 -noappend -no-progress >/dev/null
sha256sum "$input" "$out/root.squashfs" >"$out/roots.sha256"
stat -c '%s %n' "$input" "$out/root.squashfs" >"$out/root-size.txt"
file "$baseline/compositor/desktop-shell.so" "$baseline/zuno-shell" "$baseline/zuno-sleep-guard"
echo "ALPHA_SESSION_ROOT_BUILT $arch"
