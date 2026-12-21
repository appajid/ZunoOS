#!/bin/bash
# Reuse the verified product roots and the enrolled rescue environment.
set -euo pipefail
umask 077
arch=$1
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
mode=${2:-initial}
case "$mode" in initial|correct-version|display-ready) ;; *) exit 2 ;; esac
version=1.3.1
base="/alpha/$arch"
repo=/mnt/zuno
root="$base/managed-alpha.squashfs"
image="$base/managed-rescue-signing-pending.img"
old="/mnt/previous/$arch"
scratch=$(mktemp -d)
loop=
source_root=
cleanup() {
    for area in root payload rescue original; do
        if mountpoint -q "$scratch/$area"; then umount "$scratch/$area"; fi
        rmdir "$scratch/$area"
    done
    if [[ -n $loop ]]; then losetup -d "$loop"; fi
    rm -f "$scratch/manifest.raucm" "$scratch/rootfs.squashfs" \
        "$scratch/construction.key" "$scratch/construction.pem" "$scratch/construction.cms"
    if [[ -n $source_root ]]; then rm -rf "$scratch/unpacked"; fi
    rmdir "$scratch"
}
trap cleanup EXIT
mkdir "$scratch/root" "$scratch/payload" "$scratch/rescue" "$scratch/original"
previous_size=0
if [[ $mode == display-ready ]]; then
    old="/mnt/rc2-source/$arch"
    previous_size=$(stat -c %s "$old/managed-alpha.squashfs")
fi
if [[ $mode == correct-version ]]; then
    old="/mnt/rc2-source/$arch"
    source_root="$old/managed-alpha.squashfs"
    read -r original_sha _ < "$base/expected-original-root.txt"
    printf '%s  %s\n' "$original_sha" "$source_root" | sha256sum -c -
    previous_size=$(stat -c %s "$source_root")
    unsquashfs -no-progress -processors 2 -d "$scratch/unpacked" "$source_root" >/dev/null
    label="$scratch/unpacked/usr/lib/zunoos/system-version"
    test "$(cat "$label")" = 1.3.0
    printf '%s\n' "$version" > "$label"
    mksquashfs "$scratch/unpacked" "$root" -comp gzip -Xcompression-level 1 \
        -b 131072 -processors 2 -noappend -no-progress >/dev/null
    sha256sum "$root" > "$base/expected-root.txt"
fi
read -r expected _ < "$base/expected-root.txt"
printf '%s  %s\n' "$expected" "$root" | sha256sum -c -
mount -t squashfs -o loop,ro "$root" "$scratch/root"
test "$(cat "$scratch/root/usr/lib/zunoos/system-version")" = "$version"
if [[ $mode == correct-version ]]; then
    mount -t squashfs -o loop,ro "$source_root" "$scratch/original"
    diff -qr --no-dereference -x system-version "$scratch/original" "$scratch/root"
    umount "$scratch/original"
    printf 'usr/lib/zunoos/system-version\n' > "$base/changed-root-files.txt"
    echo "ALPHA_RC2_VERSION_ROOT_READY $arch"
fi
for role in update bootstrap; do
    for name in ca.pem crl.pem leaf.pem; do
        cmp "$scratch/root/usr/lib/zunoos/trust/$role/$name" "/mnt/previous/public/$role/$name"
    done
    cat "/mnt/previous/public/$role/ca.pem" "/mnt/previous/public/$role/crl.pem" |
        cmp "$scratch/root/usr/lib/zunoos/trust/$role/keyring.pem" -
done
if [[ $mode == display-ready ]]; then
    cmp "$repo/config/desktop-display/start-weston" "$scratch/root/usr/lib/zunoos/start-weston"
    test -x "$scratch/root/usr/lib/zunoos/start-weston"
    cmp "$repo/config/desktop-display/compositor.conf" "$scratch/root/etc/systemd/system/zuno-session.service.d/zzz-rc2-display.conf"
fi
test -x "$scratch/root/usr/lib/zunoos/zuno-sleep-guard"
test "$(readlink "$scratch/root/etc/systemd/system/sleep.target.requires/zuno-sleep-guard.service")" = ../zuno-sleep-guard.service
test ! -e "$scratch/root/etc/systemd/system/systemd-suspend.service.d/90-zuno-qemu-probe.conf"
umount "$scratch/root"

loop=$(losetup --find --show --partscan "$image")
mount "${loop}p3" "$scratch/rescue"
policy="$scratch/rescue/etc/zunoos"
{ printf 'ZUNO_RESCUE_PIN_V1\n'; cat "$policy/install-source.pin"; } | cmp "$old/rescue-template-pin.txt" -
if [[ $mode == correct-version ]]; then
    test ! -e "$policy/install-source.pin.cms"
else
    cmp "$policy/install-source.pin.cms" "$old/rescue-template-pin.cms"
    rm "$policy/install-source.pin.cms"
fi
mount "${loop}p4" "$scratch/payload"
template="$scratch/payload/install-template.img"
read -r pin_arch old_template < "$policy/install-source.pin"
test "$pin_arch" = "$arch"
printf '%s  %s\n' "$old_template" "$template" | sha256sum -c -
python3 "$repo/scripts/patch-ca-rescue-template.py" "$template" "$root" \
    "$repo/evidence/c2-r1/$arch-corrected-template.json" "$previous_size"
python3 "$repo/scripts/audit-rc2-template.py" "$template" "$expected" "$(stat -c %s "$root")" \
    "$repo/evidence/c2-r1/$arch-corrected-template.json" > "$base/template-verification.json"
template_sha=$(sha256sum "$template" | cut -d' ' -f1)
printf '%s %s\n' "$arch" "$template_sha" > "$policy/install-source.pin"
{ printf 'ZUNO_RESCUE_PIN_V1\n'; cat "$policy/install-source.pin"; } > "$base/rescue-template-pin.txt"
sync -f "$scratch/payload"
sync -f "$scratch/rescue"
umount "$scratch/payload"
umount "$scratch/rescue"
losetup -d "$loop"
loop=

openssl genpkey -quiet -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out "$scratch/construction.key"
openssl req -new -x509 -days 3 -sha256 -key "$scratch/construction.key" \
    -subj '/CN=ZunoOS disposable RC2 construction envelope' -out "$scratch/construction.pem"
cp "$root" "$scratch/root/rootfs.squashfs"
cat > "$scratch/root/manifest.raucm" <<MANIFEST
[update]
compatible=zunoos-managed-alpha-$arch-update
version=$version
[bundle]
format=verity
[image.rootfs]
filename=rootfs.squashfs
MANIFEST
rauc bundle --cert="$scratch/construction.pem" --key="$scratch/construction.key" \
    "$scratch/root" "$base/construction.raucb"
mv "$scratch/root/manifest.raucm" "$scratch/manifest.raucm"
mv "$scratch/root/rootfs.squashfs" "$scratch/rootfs.squashfs"
python3 - "$base/construction.raucb" "$scratch/construction.cms" <<'PY'
from pathlib import Path
import sys

with Path(sys.argv[1]).open('rb') as source:
    source.seek(-8, 2)
    size = int.from_bytes(source.read(8), 'big')
    assert 0 < size <= 65536 and (source.tell() - 8 - size) % 4096 == 0
    source.seek(-8-size, 2)
    Path(sys.argv[2]).write_bytes(source.read(size))
PY
openssl cms -verify -binary -inform DER -in "$scratch/construction.cms" \
    -CAfile "$scratch/construction.pem" -purpose any -out "$base/update-manifest.raucm"
grep -Fx "sha256=$expected" "$base/update-manifest.raucm"
grep -Fx "version=$version" "$base/update-manifest.raucm"
echo "ALPHA_RC2_SIGNING_INPUTS_READY $arch"
