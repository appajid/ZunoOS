#!/bin/bash
set -euo pipefail
export LC_ALL=C
src=/mnt/previous/amd64/cold-r7
out=/alpha/amd64/cold-r9
mkdir -p "$out"
test ! -e "$out/root.squashfs"
(cd "$src" && sha256sum -c artifacts.sha256)
w=$(mktemp -d)
mount -t tmpfs -o size=40M tmpfs "$w"
trap 'umount -R "$w"; rmdir "$w"' EXIT
mkdir "$w"/{base,upper,work,merged,check}
mount -o loop,ro "$src/root.squashfs" "$w/base"
mount -t overlay overlay -o "lowerdir=$w/base,upperdir=$w/upper,workdir=$w/work" "$w/merged"
lib="$w/merged/usr/lib/zunoos"
for name in mount-app-pack mount-verity-pack; do install -m755 "/mnt/zuno/config/app-profiles/$name" "$lib/$name"; done
# Derive reproducible salt from the already authenticated release payload.
salt=$(awk '$2=="android.squashfs" {print $1}' "$src/artifacts.sha256")
bytes=$(stat -c %s "$src/android.squashfs")
((bytes % 4096 == 0))
blocks=$((bytes/4096))
flags=(--no-superblock --format=1 --hash=sha256 --data-block-size=4096 --hash-block-size=4096 --salt="$salt")
touch "$w/tree"
veritysetup format "${flags[@]}" --data-blocks="$blocks" "$src/android.squashfs" "$w/tree" >"$out/verity-format.txt"
digest=$(awk '/^Root hash:/ {print $NF}' "$out/verity-format.txt")
[[ $digest =~ ^[0-9a-f]{64}$ ]]
cat "$src/android.squashfs" "$w/tree" > "$out/android.tmp"
total=$(stat -c %s "$out/android.tmp")
# Existing authorized packs must retain their original fallback.
! awk -v n="$total" '$2==n {found=1} END {exit !found}' "$lib/android-pack.pin" || exit 1
printf '%s %s %s %s\n' "$total" "$blocks" "$salt" "$digest" > "$lib/android-pack.verity"
veritysetup verify "${flags[@]}" --hash-offset="$bytes" --data-blocks="$blocks" "$out/android.tmp" "$out/android.tmp" "$digest"
# Exercise logged rejection of a changed data block, tree block and root pin on a small proxy.
head -c 1048576 /dev/urandom > "$w/probe"
touch "$w/probe.tree"
probehash=$(veritysetup format "${flags[@]}" "$w/probe" "$w/probe.tree" | awk '/^Root hash:/ {print $NF}')
cat "$w/probe" "$w/probe.tree" > "$w/valid"
check_probe() { veritysetup verify "${flags[@]}" --hash-offset=1048576 --data-blocks=256 "$1" "$1" "$2"; }
check_probe "$w/valid" "$probehash"
for offset in 524288 1048576; do
    cp "$w/valid" "$w/bad"
    python3 - "$w/bad" "$offset" <<'FLIP'
import sys
with open(sys.argv[1],"r+b") as f:
    pos=int(sys.argv[2]); f.seek(pos); value=f.read(1); f.seek(pos); f.write(bytes([value[0]^1]))
FLIP
    if check_probe "$w/bad" "$probehash"; then exit 1; fi
done
if check_probe "$w/valid" "$(printf '%064d' 0)"; then exit 1; fi
echo ZUNO_VERITY_INTEGRITY_CHECKS_PASSED
mksquashfs "$w/merged" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o loop,ro "$out/root.tmp" "$w/check"
for name in mount-app-pack mount-verity-pack android-pack.pin android-pack.verity; do cmp "$lib/$name" "$w/check/usr/lib/zunoos/$name"; done
umount "$w/check"
mv "$out/android.tmp" "$out/android.squashfs"
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum android.squashfs root.squashfs >artifacts.sha256)
echo ZUNO_VERITY_IMAGE_VERIFIED
