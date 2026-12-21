#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in arm64|amd64) ;; *) exit 2;; esac
base="build/a33-convergence-r1/$arch"
public=build/a33-convergence-r1/public/rescue
dir=$(mktemp -d)
loop=
cleanup() {
    if mountpoint -q "$dir"; then umount "$dir"; fi
    if [ -n "$loop" ]; then losetup -d "$loop"; fi
    rmdir "$dir"
}
trap cleanup EXIT
for phase in overlap retired; do
    image="$base/rescue-$phase.img"
    loop=$(losetup --find --show --partscan "$image")
    mount "${loop}p3" "$dir"
    test ! -e "$dir/usr/bin/zuno-provision-core"
    mv "$dir/usr/bin/zuno-provision" "$dir/usr/bin/zuno-provision-core"
    install -m755 rescue/provision-verified.sh "$dir/usr/bin/zuno-provision"
    install -m755 "$base/zuno-rescue-verify" "$dir/usr/bin/zuno-rescue-verify"
    install -d -m755 "$dir/usr/lib/zunoos/trust/rescue" "$dir/opt/a33-signatures"
    for name in ca.pem crl.pem; do
        install -m644 "$public/$phase/$name" "$dir/usr/lib/zunoos/trust/rescue/$name"
    done
    for name in old new update-role wrong-arch; do
        install -m644 "$base/rescue-signatures/$name.cms" "$dir/opt/a33-signatures/$name.cms"
    done
    install -m644 "$base/rescue-signatures/new.cms" "$dir/etc/zunoos/install-source.pin.cms"
    sync -f "$dir"
    umount "$dir"
    losetup -d "$loop"
    loop=
    chmod 444 "$image"
    echo "A33_RESCUE_MEDIA_READY $arch $phase"
done
