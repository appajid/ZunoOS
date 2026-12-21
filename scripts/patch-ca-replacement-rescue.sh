#!/bin/bash
set -euo pipefail
arch=$1
mode=$2
case "$arch" in arm64|amd64) ;; *) exit 2;; esac
base=build/a33-ca-replacement-r1
out="$base/$arch"
dir=$(mktemp -d)
loop=
scratch=
cleanup() {
    if mountpoint -q "$dir/payload"; then umount "$dir/payload"; fi
    if [ -d "$dir/payload" ]; then rmdir "$dir/payload"; fi
    if mountpoint -q "$dir"; then umount "$dir"; fi
    if [ -n "$loop" ]; then losetup -d "$loop"; fi
    if [ -n "$scratch" ]; then
        if mountpoint -q "$scratch"; then umount "$scratch"; fi
        rmdir "$scratch"
    fi
    rmdir "$dir"
}
trap cleanup EXIT
with_media() {
    test -f "$out/rescue-$1.img"
    loop=$(losetup --find --show --partscan "$out/rescue-$1.img")
    mount "${loop}p3" "$dir"
}
finish() {
    sync -f "$dir"
    umount "$dir"
    losetup -d "$loop"
    loop=
}
if [ "$mode" = template ]; then
    scratch=$(mktemp -d /var/tmp/zuno-rescue-template-XXXXXX)
    mount -t tmpfs -o size=1600M tmpfs "$scratch"
    mkdir "$dir/payload"
    loop=$(losetup --find --show --partscan "$out/rescue-new.img")
    mount "${loop}p4" "$dir/payload"
    unsquashfs -processors 2 -no-progress -d "$scratch/root" "$out/new.squashfs" >/dev/null
    rm "$scratch/root/usr/lib/zunoos/abqa-agent" "$scratch/root/usr/lib/zunoos/c1-admission-tests"
    rm "$scratch/root/etc/systemd/system/zuno-abqa.service" "$scratch/root/etc/systemd/system/multi-user.target.wants/zuno-abqa.service"
    mksquashfs "$scratch/root" "$out/new-ordinary.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress >/dev/null
    cmp "$scratch/root/usr/lib/zunoos/trust/update/ca.pem" "$base/public/new-update/ca.pem"
    cmp "$scratch/root/usr/lib/zunoos/trust/update/crl.pem" "$base/public/new-update/crl.pem"
    python3 scripts/patch-ca-rescue-template.py "$dir/payload/install-template.img" "$out/new-ordinary.squashfs" "evidence/c2-r1/$arch-corrected-template.json"
    sha256sum "$dir/payload/install-template.img" | cut -d' ' -f1 > "$out/rescue-new-template.sha256"
    sha256sum "$out/new-ordinary.squashfs" | cut -d' ' -f1 > "evidence/a3.3-ca-replacement-r1/$arch-rescue-ordinary.sha256"
    sync -f "$dir/payload"
    umount "$dir/payload"
    losetup -d "$loop"
    loop=
    rmdir "$dir/payload"
elif [ "$mode" = template-audit ]; then
    mkdir "$dir/payload"
    loop=$(losetup --find --show --partscan --read-only "$out/rescue-new.img")
    mount -o ro,noload "${loop}p4" "$dir/payload"
    python3 scripts/audit-ca-replacement.py "$arch" "$dir/payload/install-template.img"
    umount "$dir/payload"
    losetup -d "$loop"
    loop=
    rmdir "$dir/payload"
elif [ "$mode" = policies ]; then
    for phase in old new; do
        with_media "$phase"
        trust="$dir/usr/lib/zunoos/trust"
        install -d -m755 "$trust/bootstrap" "$dir/opt/ca-replacement"
        for file in ca.pem crl.pem; do
            install -m644 "$base/public/$phase-rescue/$file" "$trust/rescue/$file"
            install -m644 "$base/public/bootstrap/$file" "$trust/bootstrap/$file"
        done
        sha256sum "$base/public/new-rescue/keyring.pem" | cut -d' ' -f1 > "$trust/bootstrap/next-policy.sha256"
        chmod 644 "$trust/bootstrap/next-policy.sha256"
        install -m755 "$out/verify-rescue" "$dir/usr/bin/zuno-rescue-verify"
        install -m755 rescue/verify-replacement-media.sh "$dir/usr/bin/zuno-verify-replacement-media"
        if [ "$phase" = new ]; then
            printf '%s %s\n' "$arch" "$(cat "$out/rescue-new-template.sha256")" > "$dir/etc/zunoos/install-source.pin"
            signature="$out/pins/new-pin-new.cms"
        else
            # The two lab clones share a filesystem UUID. Pin the source root
            # to the first virtio disk before attaching the replacement read only.
            sed -i 's@root=UUID=[^ ]*@root=/dev/vda3@' "$dir/boot/grub/grub.cfg"
            grep -q 'root=/dev/vda3' "$dir/boot/grub/grub.cfg"
            signature="$out/pins/old.cms"
        fi
        install -m644 "$signature" "$dir/etc/zunoos/install-source.pin.cms"
        for file in old new update-role; do
            source="$out/pins/$file.cms"
            if [ "$phase" = new ]; then source="$out/pins/new-pin-$file.cms"; fi
            install -m644 "$source" "$dir/opt/ca-replacement/$file.cms"
        done
        finish
    done
    chmod 444 "$out/rescue-new.img"
elif [ "$mode" = approval ]; then
    with_media old
    for file in rescue-approve rescue-self rescue-wrong-arch rescue-wrong-digest; do
        install -m644 "$out/pins/$file.cms" "$dir/opt/ca-replacement/$file.cms"
    done
    finish
    chmod 444 "$out/rescue-old.img"
else
    exit 2
fi
echo "CA_REPLACEMENT_RESCUE_READY $arch $mode"
