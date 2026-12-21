#!/bin/sh
set -eu
arch=$1
repo=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
boot=$(sed -n 's/.*path=\/var\/log\/zuno-hardware\/\([a-f0-9-]*\)-boot-.*/\1/p' "$repo/evidence/m8-thinkpad-round5/diagnostics3-$arch.serial.log" | head -n1)
[ ${#boot} = 36 ]
case "$arch" in
 amd64) L=$(losetup --find --show --partscan --read-only "$repo/build/desktop-diag7-amd64/test-result.img");part=${L}p2;;
 arm64) L=$(losetup --find --show --read-only "$repo/build/desktop-diag7-arm64/result-evidence.vfat");part=$L;;
 *)exit 64;;esac
root=$(mktemp -d)
cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L";rmdir "$root";};trap cleanup EXIT
mount -o ro "$part" "$root"
out="$repo/evidence/m8-thinkpad-round5/final-$arch-logs"
mkdir -p "$out"
cp "$root/zunoos-m8/$boot"*.log "$root/zunoos-m8/menu-$boot.log" "$out/"
grep -q 'NETWORK_TRANSFER_FAILED curl_exit=7' "$out/menu-$boot.log"
grep -q 'curl: (7)' "$out/menu-$boot.log"
grep -q POWEROFF_REQUESTED "$out/menu-$boot.log"
[ "$(find "$out" -name '*manual*.log' | wc -l)" -ge 2 ]
printf 'FINAL_SAVED_FAILURE_EVIDENCE_AUDIT_PASSED arch=%s boot=%s\n' "$arch" "$boot"
