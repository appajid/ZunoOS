#!/bin/bash
set -euo pipefail
umask 077
arch=$1
case "$arch" in
amd64) pin=c47e2aef841f7ff4ca6aed10e41e6deb976a176739b598315c27ddf99c199317 ;;
arm64) pin=05ef61c70a97477e19239f0d0a42960b73ba7f653243578127e53d5cc620d1c1 ;;
*) exit 2 ;;
esac
previous_version=1.3.1
version=1.3.2
if [[ ${2:-} == mousepad ]]; then
    version=1.3.3
    case "$arch" in
    amd64) pin=c5f5ca3fcc77b966cf2e3cc9290942da9bfdc1e83123b95e3783e99d82e8be0b ;;
    arm64) pin=f7315b1ab8b998f7a50c20e918501d33d4c55993c35ca08183b47e753d83a0b1 ;;
    esac
fi
if [[ ${2:-} == net ]]; then
    previous_version=1.3.3
    version=1.3.4
    case "$arch" in
    amd64) pin=c6df7d8941611bc6ac132f97c5896661936299240182bd4e86d3c35d93e7a46e ;;
    arm64) pin=da1dfa6b5dc9012694cb271ad0d3f1dffc46dfb7b9391cd1e65d7b289a01901c ;;
    esac
fi
if [[ ${2:-} == gnumeric ]]; then
    previous_version=1.3.4
    version=1.3.5
    case "$arch" in
    amd64) pin=6ae6f21ba685e2dfaec9576ddd0159776b0b18f9f4488dbad486a8381d3847af ;;
    arm64) pin=3ec1531189d74c0b638c61ab6017a173cb3bb6c732d0ece4afd47143426e6561 ;;
    esac
fi
if [[ ${2:-} == abiword ]]; then
    previous_version=1.3.5
    version=1.3.6
    case "$arch" in
    amd64) pin=861175c2b447b8b6f167f58dcc13dd2d4639832c9685339da8f210b3f19edd0a ;;
    arm64) pin=382b938885218513f38a6917dc2c97932fb0c804500276057d7cbf6eac67fb15 ;;
    esac
fi
if [[ ${2:-} == drawing ]]; then
    previous_version=1.3.6
    version=1.3.7
    case "$arch" in
    amd64) pin=a748dcd79e2b2d450490bcb2784f501a3b7a98410a195d3dfff32ee0d2b2d9bb ;;
    arm64) pin=1bb1e1e64acc156bd07ddea1fed6f10b810f2100f6fd4b878092657b203b520e ;;
    esac
fi
if [[ ${2:-} == geany ]]; then
    previous_version=1.3.7
    version=1.3.8
    case "$arch" in
    amd64) pin=a7ffb6708677c07b1bf23e0c7775104c0e1b7a51d938736902ce1ab88e4d6588 ;;
    arm64) pin=3c3743d4006514bacad62e7b4650d245ab69c991a01ac6be6c5b8c3114bd2492 ;;
    esac
fi
if [[ ${2:-} == xarchiver ]]; then
    previous_version=1.3.8
    version=1.3.9
    case "$arch" in
    amd64) pin=932146c789173ea5525d2b8bcaf3cc061fa3ae29ce0154c59854c7b1001bb7f8 ;;
    arm64) pin=0b6c7bfaa0f187c542dd1df8939fd7342917454cf6148b9a63e1c1ba2f0820db ;;
    esac
fi
source_root=/mnt/previous/$arch/root.squashfs
if [[ ${2:-} == a4-uninstall ]]; then
    previous_version=1.3.9
    version=1.3.10
    source_root=/mnt/previous/$arch/revision-2/root.squashfs
    case "$arch" in
    amd64) pin=d21dc58e7a506ec30a7cdca6788b8c4df21d48fb2096b6f6ba2e8a10b851529a ;;
    arm64) pin=cfc5a1ccd1cb2a7383d660298dd7584c6a8c94bf7510e3954ccc7d597530345d ;;
    esac
fi
if [[ ${2:-} == fresh-retention ]]; then
    previous_version=1.3.10
    version=1.3.11
    case "$arch" in
    amd64) pin=4ecd5e0e14a92fcd380361fb9d98a197b66d10c65cb2b9d7b8572a949923095d ;;
    arm64) pin=e4f1500dafbda3f8c06059926bfee956ffefe1332eb3cecbe48fe6cab89d0992 ;;
    esac
fi
if [[ ${2:-} == desktop-update ]]; then
    version=1.3.12
    previous_version=1.3.11
    source_root=/signed/root.squashfs
    case "$arch" in
    amd64) pin=16723b98f9f08eaabeb6dc695856afc90c346e58381add9c294701246d3f614f
           picker_pin=a442c9b3030c3735a37a3d0bf5bb6b3f142c56302a6038b79f7dc4a3754425b2 ;;
    arm64) pin=e627d1e3a59d239ac22d25add1e040a6e0ffa2cd0d203c34784bb8a02dfdc1ba
           picker_pin=8df366d35f0f1c367815307fc9174f06a631013750e85fcd7db92e2f19a47df9 ;;
    esac
fi
out=/alpha/$arch
previous_out=$out
if [[ ${2:-} == r2 ]]; then out=/alpha/revision-2/$arch; fi
mkdir -p "$out"
printf '%s  %s\n' "$pin" "$source_root" | sha256sum -c -
work=$(mktemp -d)
mount -t tmpfs -o size=900M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{lower,upper,merged,owork,input,verify}
mount -o loop,ro "$source_root" "$work/lower"
if [[ ${2:-} == r2 ]]; then
    mount -o loop,ro "$previous_out/root.squashfs" "$work/verify"
    stat -c 'SOURCE_ROOT %a %u %g' "$work/lower"
    stat -c 'FAILED_ROOT %a %u %g' "$work/verify"
    test "$(stat -c %a "$work/verify")" = 700
    test "$(stat -c %a "$work/lower")" = 755
    umount "$work/verify"
fi
# OverlayFS takes the permissions of its upper directory for the merged root.
chown --reference="$work/lower" "$work/upper"
chmod --reference="$work/lower" "$work/upper"
mount -t overlay overlay -o "lowerdir=$work/lower,upperdir=$work/upper,workdir=$work/owork" "$work/merged"
test "$(cat "$work/merged/usr/lib/zunoos/system-version")" = "$previous_version"
printf '%s\n' "$version" > "$work/merged/usr/lib/zunoos/system-version"
if [[ ${2:-} == desktop-update ]]; then
    echo "$picker_pin  /picker/trial.squashfs" | sha256sum -c -
    sdk=/var/tmp/zuno-compiler.m4-$arch
    mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
    if [[ "$arch" == amd64 && ! -e /proc/sys/fs/binfmt_misc/qemu-x86_64 ]]; then
        cat /usr/lib/binfmt.d/qemu-x86_64.conf > /proc/sys/fs/binfmt_misc/register
    fi
    mount --bind /dev "$sdk/dev"
    mount -t proc proc "$sdk/proc"
    cp -r /input/updater "$sdk/desktop-picker-updater"
    chroot "$sdk" sh -ec 'cd /desktop-picker-updater && cargo test --offline --locked && cargo build --release --offline --locked'
    updater=usr/lib/zunoos/zuno-update
    stat -c 'PREVIOUS_UPDATER_BYTES %s' "$work/lower/$updater"
    install -m755 "$sdk/desktop-picker-updater/target/release/zuno-update" "$work/merged/$updater"
    stat -c 'NEW_UPDATER_BYTES %s' "$work/merged/$updater"
    mkdir "$work/picker"
    mount -o loop,ro /picker/trial.squashfs "$work/picker"
    for path in usr/lib/zunoos/{zuno-shell,zuno-controls} etc/systemd/system/{state-inbox.mount,zuno-desktop-update@.service}; do
        cp --preserve=mode,ownership,xattr "$work/picker/$path" "$work/merged/$path"
        cmp "$work/picker/$path" "$work/merged/$path"
    done
fi
root="$work/input/rootfs.squashfs"
mksquashfs "$work/merged" "$root" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o loop,ro "$root" "$work/verify"
reference=lower
if [[ ${2:-} == desktop-update ]]; then
    reference=merged
fi
diff -qr --no-dereference -x system-version "$work/$reference" "$work/verify"
test "$(cat "$work/verify/usr/lib/zunoos/system-version")" = "$version"
for tree in "$reference" verify; do
    (cd "$work/$tree" && find . -xdev -printf '%P\t%m\t%U\t%G\t%y\0' | LC_ALL=C sort -z) > "$work/$tree.meta"
done
cmp "$work/$reference.meta" "$work/verify.meta"
echo "ROOT_MODES_OWNERS_AND_TYPES_MATCH $arch"
openssl x509 -in "$work/verify/usr/lib/zunoos/trust/update/leaf.pem" -outform DER | sha256sum | grep '^acfd7c9e0f39b9b307fe369d6e74d632b7846cdb00816e1d74fb1eb3283c758a '
umount "$work/verify"
cat > "$work/input/manifest.raucm" <<MANIFEST
[update]
compatible=zunoos-managed-alpha-$arch-update
version=$version
[bundle]
format=verity
[image.rootfs]
filename=rootfs.squashfs
MANIFEST
openssl req -new -newkey rsa:3072 -nodes -x509 -days 1 -subj '/CN=Disposable construction envelope' -keyout "$work/key" -out "$work/cert" 2>/dev/null
test ! -e "$out/update-manifest.raucm"
rauc bundle --cert="$work/cert" --key="$work/key" "$work/input" "$out/construction.raucb"
python3 - "$out/construction.raucb" "$work/envelope" <<'PY'
from pathlib import Path
import sys
with open(sys.argv[1],'rb') as f:
    f.seek(-8,2)
    size=int.from_bytes(f.read(8),'big')
    assert 0<size<=65536 and (f.tell()-8-size)%4096==0
    f.seek(-8-size,2)
    Path(sys.argv[2]).write_bytes(f.read(size))
PY
openssl cms -verify -binary -inform DER -in "$work/envelope" -CAfile "$work/cert" -purpose any -out "$work/manifest"
grep -Fx "sha256=$(sha256sum "$root" | cut -d' ' -f1)" "$work/manifest"
grep -Fx "version=$version" "$work/manifest"
cp "$root" "$out/root.squashfs"
cp "$work/manifest" "$out/update-manifest.raucm"
echo "NOTEPAD_AB_MANIFEST_READY $arch"
