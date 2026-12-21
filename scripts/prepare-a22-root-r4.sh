#!/bin/bash
set -euo pipefail
cd /mnt/zuno
E=evidence/a2.2-r3
for a in arm64 amd64;do
 [ "$(cat "$E/$a-native.exit")" = 0 ];D=build/a22-r3-$a;B=build/a22-native-r8-$a
 [ ! -e "$D/root-v1.squashfs" ]
 L=$(losetup --find --show --partscan build/a22-r2-stage-$a/stage.img);part=$L;[ "$a" != amd64 ] || part=${L}p1
 r=$(mktemp -d);mount "$part" "$r"
 cleanup(){ if mountpoint -q "$r";then umount "$r";fi;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
 set +e
 chroot "$r" /usr/bin/zuno-app-runtime verify > "$E/$a-before-slot-verify.log" 2>&1
 before=$?;set -e;[ "$before" = 1 ];echo "$before" > "$E/$a-before-slot-verify.exit"
 install -m755 "$B/zuno-app-runtime" "$r/usr/bin/zuno-app-runtime"
 chroot "$r" /usr/bin/zuno-app-runtime verify > "$E/$a-after-slot-verify.log" 2>&1
 echo 0 > "$E/$a-after-slot-verify.exit"
 chroot "$r" systemd-analyze verify zuno-login.socket zuno-login@.service zuno-session.service zuno-app.service zuno-portal.service zuno-platform.service > "$E/$a-unit-verify.txt" 2>&1
 mksquashfs "$r" "$D/root-v1.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress
 cleanup;trap - EXIT
 python3 scripts/record_m9_payload.py "$D" v1
 echo 0 > "$E/$a-payload-ready.exit"
done
echo A22_R8_ROOTS_READY
