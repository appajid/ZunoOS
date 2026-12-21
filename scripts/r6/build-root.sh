#!/bin/bash
# Turn an extracted, reviewed system root into an R6 root with per-slot boot records.
# usage: build-root.sh ARCH ROOT TOOLS OUT.squashfs VERSION
# TOOLS holds zuno-bootcheck and zuno-update for ARCH. ROOT is changed in place.
set -euo pipefail
export LC_ALL=C
trap 'echo "R6_ROOT failed at line $LINENO" >&2' ERR
arch=${1:?}; root=$(cd "${2:?}" && pwd -P); tools=${3:?}; out=${4:?}; version=${5:?}
here=$(cd "$(dirname "$0")/../.." && pwd -P)
case "$arch" in arm64) machine=AArch64;; amd64) machine=X86-64;; *) exit 64;; esac
[[ $version =~ ^[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}$ ]]
test "$root" != / && test "$(id -u)" = 0 && test ! -e "$out"
grep -Fxq "compatible=zunoos-managed-alpha-$arch-update" "$root/etc/rauc/system.conf"
for t in zuno-bootcheck zuno-update; do readelf -h "$tools/$t" | grep -q "Machine:.*$machine"; done
install -o0 -g0 -m755 "$tools/zuno-bootcheck" "$tools/zuno-update" "$root/usr/lib/zunoos/"
echo "$version" > "$root/usr/lib/zunoos/system-version"
# Name the release for people. ID and VERSION_ID stay as they are: app packs are
# systemd extensions, and their extension-release must match those two fields.
for os in "$root/usr/lib/os-release" "$root/etc/os-release"; do
 [ -L "$os" ] && continue
 before=$(grep -E '^(ID|VERSION_ID)=' "$os")
 sed -i -e '/^IMAGE_VERSION=/d' -e "s/^PRETTY_NAME=.*/PRETTY_NAME=\"ZunoOS $version Managed Alpha\"/" "$os"
 echo "IMAGE_VERSION=$version" >> "$os"
 test "$(grep -E '^(ID|VERSION_ID)=' "$os")" = "$before"
done
printf 'ZunoOS %s Managed Alpha\n\n' "$version" > "$root/etc/issue"
printf 'ZunoOS %s Managed Alpha\n' "$version" > "$root/etc/issue.net"
# An optional rebuilt desktop shell. Settings and the picker keep their reviewed builds.
if [ -e "$tools/zuno-shell" ]; then
 readelf -h "$tools/zuno-shell" | grep -q "Machine:.*$machine"
 install -o0 -g0 -m755 "$tools/zuno-shell" "$root/usr/lib/zunoos/zuno-shell"
fi
# The updater activates a slot itself, only after it has checked the written payload.
sed -i '/^activate-installed=/d;/^\[system\]$/a activate-installed=false' "$root/etc/rauc/system.conf"
test "$(grep -c '^activate-installed=false$' "$root/etc/rauc/system.conf")" = 1
install -m755 "$here/config/installer/initramfs-bootcheck-hook" "$root/etc/initramfs-tools/hooks/zuno-bootcheck"
install -m755 "$here/config/installer/initramfs-bootcheck-premount" "$root/etc/initramfs-tools/scripts/local-premount/00-zuno-bootcheck"
# The slot boots zuno-vmlinuz. Find the one versioned kernel with the same bytes.
kernel=
for f in "$root"/boot/vmlinuz-*; do
 cmp -s "$f" "$root/boot/zuno-vmlinuz" || continue
 test -z "$kernel"; kernel=${f##*/vmlinuz-}
done
test -n "$kernel" && test -s "$root/lib/modules/$kernel/modules.dep"
# Extend the reviewed initramfs instead of regenerating it, so its signed drivers
# and earlier fixes stay byte for byte. The hook above serves later regenerations.
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
unmkinitramfs "$root/boot/zuno-initrd" "$work/old"
test ! -e "$work/old/main" && test -L "$work/old/sbin"
# Running twice must give the same result as running once.
rm -f "$work/old/usr/sbin/zuno-bootcheck" "$work/old/scripts/local-premount/00-zuno-bootcheck"
rm -rf "$work/old/usr/lib/zunoos"
sed -i '/zuno-bootcheck/d;/^\[ -e \/conf\/param.conf \] && \. \/conf\/param.conf$/d' "$work/old/scripts/local-premount/ORDER"
cp -a "$work/old" "$work/new"
install -m755 "$tools/zuno-bootcheck" "$work/new/usr/sbin/zuno-bootcheck"
install -D -m644 "$root/usr/lib/zunoos/trust/update/leaf.pem" "$work/new/usr/lib/zunoos/trust/update/leaf.pem"
install -m755 "$here/config/installer/initramfs-bootcheck-premount" "$work/new/scripts/local-premount/00-zuno-bootcheck"
source_line='[ -e /conf/param.conf ] && . /conf/param.conf'
{ printf '/scripts/local-premount/00-zuno-bootcheck "$@"\n%s\n' "$source_line"
  awk -v l="$source_line" '{print} NF{print l}' "$work/old/scripts/local-premount/ORDER"; } > "$work/new/scripts/local-premount/ORDER"
(cd "$work/new" && find . -print0 | sort -z | cpio --quiet --reproducible -o -0 -H newc -R 0:0) | gzip -n -6 > "$work/initrd"
# Prove the finished file differs only by the checker, its certificate and its hook.
unmkinitramfs "$work/initrd" "$work/proof"
changes=$(diff -rq --no-dereference "$work/old" "$work/proof" || :)
expected="Files $work/old/scripts/local-premount/ORDER and $work/proof/scripts/local-premount/ORDER differ
Only in $work/proof/scripts/local-premount: 00-zuno-bootcheck
Only in $work/proof/usr/lib: zunoos
Only in $work/proof/usr/sbin: zuno-bootcheck"
test "$(sort <<<"$changes")" = "$(sort <<<"$expected")" || { echo "$changes" >&2; false; }
for need in usr/sbin/cryptsetup usr/sbin/grub-editenv scripts/init-bottom/00-zuno-m12; do test -x "$work/proof/$need"; done
find "$work/proof/usr/lib" -name libcrypto.so.3 | grep -q .
cat "$work/initrd" > "$root/boot/initrd.img-$kernel"
ln -f "$root/boot/initrd.img-$kernel" "$root/boot/zuno-initrd"
rm -rf "$work"; trap - EXIT
mksquashfs "$root" "$out" -comp gzip -Xcompression-level 1 -b 131072 -noappend -no-progress >/dev/null
size=$(stat -c %s "$out"); test "$size" -lt $((512*1024*1024)); test $((size%4096)) = 0
echo "R6_ROOT arch=$arch version=$version bytes=$size sha256=$(sha256sum "$out" | cut -c1-64) initrd=$(stat -c %s "$root/boot/zuno-initrd")"
