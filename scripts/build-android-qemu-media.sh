#!/bin/bash
# Give QEMU independently compressible blocks and keep authentication in the guest.
set -euo pipefail
export LC_ALL=C
src=/mnt/previous/amd64/cold-r9
root_dir=$src
out=/alpha/amd64/cold-r10
filename=android.raw
compression=(-noD -noF -comp zstd -b 64K)
if [ "${1:-}" = lz4 ]; then
    root_dir=/mnt/fast-root/amd64/cold-r15
    (cd "$root_dir" && sha256sum -c root.sha256)
    out=/alpha/amd64/cold-r17
    filename=android.squashfs
    compression=(-comp lz4 -Xhc -b 64K)
elif [ "${1:-}" = lz4-16k ]; then
    src=/mnt/previous/amd64/cold-r17
    root_dir=/mnt/fast-root/amd64/cold-r18
    (cd "$root_dir" && sha256sum -c root.sha256)
    out=/alpha/amd64/cold-r19
    filename=android.squashfs
    compression=(-comp lz4 -Xhc -b 16K)
fi
mkdir -p "$out"
test ! -e "$out/root.squashfs"
(cd "$src" && sha256sum -c artifacts.sha256)
w=$(mktemp -d)
mount -t tmpfs -o size=64M tmpfs "$w"
trap 'umount -R "$w"; rmdir "$w"' EXIT
mkdir "$w"/{root,pack,checked,upper,work,merged}
mount -o loop,ro "$root_dir/root.squashfs" "$w/root"
mount -o loop,ro "$src/android.squashfs" "$w/pack"
disk="$out/$filename"
test ! -e "$disk"
mksquashfs "$w/pack" "$disk" "${compression[@]}" -noappend -no-progress -processors 2
mount -o ro,loop "$disk" "$w/checked"
diff -qr --no-dereference "$w/pack" "$w/checked"
for dir in pack checked; do
    (cd "$w/$dir" && find . -xdev -printf '%P\t%m\t%U\t%G\t%y\t%T@\0' | sort -z) > "$w/$dir.meta"
done
cmp "$w/pack.meta" "$w/checked.meta"
umount "$w/checked"
bytes=$(stat -c %s "$disk")
((bytes % 4096 == 0))
blocks=$((bytes/4096))
salt=$(awk '$2=="android.squashfs" {print $1}' "$src/artifacts.sha256")
opts=(--no-superblock --format=1 --hash=sha256 --data-block-size=4096 --hash-block-size=4096 --data-blocks="$blocks" --salt="$salt")
touch "$w/tree"
veritysetup format "${opts[@]}" "$disk" "$w/tree" > "$out/verity-format.txt"
digest=$(awk '/^Root hash:/ {print $NF}' "$out/verity-format.txt")
[[ $digest =~ ^[0-9a-f]{64}$ ]]
cat "$w/tree" >> "$disk"
veritysetup verify "${opts[@]}" --hash-offset="$bytes" "$disk" "$disk" "$digest"
total=$(stat -c %s "$disk")
mount -t overlay overlay -o "lowerdir=$w/root,upperdir=$w/upper,workdir=$w/work" "$w/merged"
lib="$w/merged/usr/lib/zunoos"
test "$(cut -d' ' -f1 "$lib/android-pack.verity")" != "$total"
printf '%s %s %s %s\n' "$total" "$blocks" "$salt" "$digest" > "$lib/android-pack-$total.verity"
install -m755 /mnt/zuno/config/app-profiles/mount-app-pack "$lib/mount-app-pack"
mksquashfs "$w/merged" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o loop,ro "$out/root.tmp" "$w/checked"
for name in mount-app-pack android-pack.verity "android-pack-$total.verity"; do cmp "$lib/$name" "$w/checked/usr/lib/zunoos/$name"; done
umount "$w/checked"
mv "$out/root.tmp" "$out/root.squashfs"
(
    cd "$out"
    sha256sum "$filename" root.squashfs > artifacts.sha256
    if [ "$filename" = android.squashfs ]; then sha256sum root.squashfs > root.sha256; fi
)
echo ZUNO_QEMU_VERIFIED_MEDIA_BUILT
