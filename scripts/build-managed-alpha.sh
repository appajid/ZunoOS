#!/bin/bash
set -euo pipefail
umask 077
arch=$1
case "$arch" in arm64|amd64) ;; *) exit 2;; esac
work=/alpha
out="$work/$arch"
repo=/mnt/zuno
old="/mnt/previous/$arch"
sdk="/var/tmp/zuno-compiler.m4-$arch"
mkdir "$sdk/managed-alpha-r1"
cp "$repo/trust/main.cpp" "$sdk/managed-alpha-r1/trust.cpp"
cp "$work/managed-alpha-pins.h" "$sdk/managed-alpha-r1/managed-alpha-pins.h"
for role in update rescue; do
    flags=()
    if [ "$role" = rescue ]; then flags+=(-DZUNO_RESCUE_VERIFIER -Wno-unused-function); fi
    chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack -DTARGET_ARCH=\\\"$arch\\\" -DZUNO_MANAGED_ALPHA ${flags[*]} /managed-alpha-r1/trust.cpp -o /managed-alpha-r1/verify-$role \$(pkg-config --cflags --libs openssl)"
    install -m755 "$sdk/managed-alpha-r1/verify-$role" "$out/verify-$role"
done
printf 'ALPHA_VERIFIERS_BUILT %s\n' "$arch"
scratch=$(mktemp -d /var/tmp/zuno-alpha-XXXXXX)
loop=
cleanup() {
    for mount in rescue payload tmp; do
        if mountpoint -q "$scratch/$mount"; then umount "$scratch/$mount"; fi
    done
    if [ -n "$loop" ]; then losetup -d "$loop"; fi
    rmdir "$scratch/rescue" "$scratch/payload" "$scratch/tmp" "$scratch"
}
mkdir "$scratch/rescue" "$scratch/payload" "$scratch/tmp"
trap cleanup EXIT
mount -t tmpfs -o size=2400M tmpfs "$scratch/tmp"
tmp="$scratch/tmp"

install_role() {
    local target=$1 role=$2
    install -d -m755 "$target"
    for name in ca.pem crl.pem leaf.pem; do
        install -m644 "$work/public/$role/$name" "$target/$name"
    done
    cat "$target/ca.pem" "$target/crl.pem" > "$target/keyring.pem"
    chmod 644 "$target/keyring.pem"
}
root="$tmp/root"
unsquashfs -no-progress -processors 2 -d "$root" "$old/new-ordinary.squashfs" >/dev/null
trust="$root/usr/lib/zunoos/trust"
install_role "$trust/update" update
install_role "$trust/bootstrap" bootstrap
install -m644 "$work/enrollment-record.json" "$trust/enrollment-record.json"
rm -f "$trust/update/phase" "$trust/bootstrap/next-policy.sha256"
install -m755 "$out/verify-update" "$root/usr/lib/zunoos/zuno-trust"
sed -i "s/^compatible=.*/compatible=zunoos-managed-alpha-$arch-update/" "$root/etc/rauc/system.conf"
# Replace the exact keyring used by RAUC, including old fallback files if present.
actual_keyring=$(sed -n '/^\[keyring\]$/,/^\[/s/^path=//p' "$root/etc/rauc/system.conf")
test -n "$actual_keyring"
case "$actual_keyring" in /*) ;; *) actual_keyring="/etc/rauc/$actual_keyring";; esac
if test "$root$actual_keyring" != "$trust/update/keyring.pem"; then
    rm -f "$root$actual_keyring"
    install -m644 "$trust/update/keyring.pem" "$root$actual_keyring"
fi
if test "$actual_keyring" != /etc/rauc/keyring.pem && test -e "$root/etc/rauc/keyring.pem"; then
    rm "$root/etc/rauc/keyring.pem"
fi
grep -E '^compatible=|^path=|^check-' "$root/etc/rauc/system.conf"
mksquashfs "$root" "$out/managed-alpha.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress >/dev/null
printf 'ALPHA_ROOT_BUILT %s\n' "$arch"

mkdir "$tmp/construction" "$tmp/content"
openssl genpkey -quiet -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out "$tmp/construction/key.pem"
openssl req -new -x509 -days 3 -sha256 -key "$tmp/construction/key.pem" \
    -subj '/CN=ZunoOS disposable construction envelope' -out "$tmp/construction/cert.pem"
cp "$out/managed-alpha.squashfs" "$tmp/content/rootfs.squashfs"
cat > "$tmp/content/manifest.raucm" <<MANIFEST
[update]
compatible=zunoos-managed-alpha-$arch-update
version=1.3.0
[bundle]
format=verity
[image.rootfs]
filename=rootfs.squashfs
MANIFEST
rauc bundle --cert="$tmp/construction/cert.pem" --key="$tmp/construction/key.pem" \
    "$tmp/content" "$out/construction.raucb"
python3 - "$out" <<'PY'
from pathlib import Path
import subprocess,sys
out=Path(sys.argv[1])
with (out/'construction.raucb').open('rb') as f:
    f.seek(-8,2)
    size=int.from_bytes(f.read(8),'big')
    assert 0 < size <= 65536
    f.seek(-8-size,2)
    cms=f.read(size)
manifest=subprocess.check_output(['openssl','cms','-verify','-binary','-inform','DER','-noverify'],input=cms)
assert b'compatible=zunoos-managed-alpha-' in manifest and b'verity-hash=' in manifest
(out/'update-manifest.raucm').write_bytes(manifest)
PY
printf 'ALPHA_UPDATE_SIGNING_INPUT_READY %s\n' "$arch"

loop=$(losetup --find --show --partscan "$out/managed-rescue-signing-pending.img")
mount "${loop}p4" "$scratch/payload"
python3 "$repo/scripts/patch-ca-rescue-template.py" "$scratch/payload/install-template.img" \
    "$out/managed-alpha.squashfs" "$repo/evidence/c2-r1/$arch-corrected-template.json"
template_sha=$(sha256sum "$scratch/payload/install-template.img" | cut -d' ' -f1)
sync -f "$scratch/payload"
umount "$scratch/payload"
mount "${loop}p3" "$scratch/rescue"
rescue="$scratch/rescue"
trust="$rescue/usr/lib/zunoos/trust"
install_role "$trust/rescue" rescue
install_role "$trust/bootstrap" bootstrap
install -m644 "$work/enrollment-record.json" "$trust/enrollment-record.json"
rm -f "$trust/bootstrap/next-policy.sha256" "$rescue/etc/zunoos/install-source.pin.cms"
rm -rf -- "$rescue/opt/ca-replacement" "$rescue/opt/a33-convergence"
install -m755 "$out/verify-rescue" "$rescue/usr/bin/zuno-rescue-verify"
printf '%s %s\n' "$arch" "$template_sha" > "$rescue/etc/zunoos/install-source.pin"
printf 'ZUNO_RESCUE_PIN_V1\n%s %s\n' "$arch" "$template_sha" > "$out/rescue-template-pin.txt"
sync -f "$rescue"
umount "$rescue"
losetup -d "$loop"
loop=
echo "ALPHA_RESCUE_SIGNING_INPUT_READY $arch"
