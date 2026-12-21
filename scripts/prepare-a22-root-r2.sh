#!/bin/bash
set -euo pipefail
cd /mnt/zuno
E=evidence/a2.2-r2
if [ ! -f "$E/amd64-native-r5.exit" ];then bash scripts/build-a22-r5.sh > "$E/native-build-r5.log" 2>&1;fi
if [ ! -f "$E/amd64-native-r6.exit" ];then bash scripts/build-a22-r6.sh > "$E/native-build-r6.log" 2>&1;fi
until [ -f "$E/input-clones.json" ];do sleep 2;done
for a in arm64 amd64;do
 [ "$(cat "$E/$a-native-r6.exit")" = 0 ]
 D=build/a22-r2-$a;B=build/a22-native-r6-$a
 L=$(losetup --find --show --partscan build/a22-r2-stage-$a/stage.img);part=$L;[ "$a" != amd64 ] || part=${L}p1
 r=$(mktemp -d);mount "$part" "$r"
 cleanup(){ if mountpoint -q "$r";then umount "$r";fi;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
 for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/lib/zunoos/settings/zuno-settings usr/share/zuno/sample-bundle/zuno-settings;do rm -f "$r/$f";install -m755 "$B/zuno-settings" "$r/$f";done
 h=$(sha256sum "$B/zuno-settings" | cut -d' ' -f1)
 for f in usr/lib/zunoos/settings/manifest usr/share/zuno/sample-bundle/manifest;do sed -i "s/^sha256=.*/sha256=$h/" "$r/$f";done
 for n in owner resources;do install -m755 "$B/session-$n" "$r/usr/lib/zunoos/zuno-session-$n";done
 install -m755 "$B/zuno-controls" "$r/usr/lib/zunoos/zuno-controls"
 install -m755 "$B/zuno-app-runtime" "$r/usr/bin/zuno-app-runtime"
 for n in zuno-login.socket zuno-login@.service;do install -m644 config/session-owner/$n "$r/etc/systemd/system/$n";done
 install -m644 config/session-owner/pam-session "$r/etc/pam.d/zuno-session"
 install -m644 config/session-owner/tmpfiles.conf "$r/etc/tmpfiles.d/zuno-login.conf"
 mkdir -p "$r/etc/systemd/system/zuno-session.service.d"
 install -m644 config/session-owner/session.conf "$r/etc/systemd/system/zuno-session.service.d/login.conf"
 rm -f "$r/etc/systemd/system/zuno-controls.service.d/login.conf" "$r/etc/systemd/system/zuno-platform.service.d/login.conf"
 for u in zuno-app zuno-picker zuno-portal;do
  mkdir -p "$r/etc/systemd/system/$u.service.d"
  install -m644 config/session-owner/admission.conf "$r/etc/systemd/system/$u.service.d/login.conf"
 done
 # Portal/platform must no longer start at boot. They are admitted on login or
 # real D-Bus activation after login; pre-login activation is refused by condition.
 for u in zuno-portal;do rm -f "$r/etc/systemd/system/multi-user.target.wants/$u.service";done
 ln -sf ../zuno-platform.service "$r/etc/systemd/system/multi-user.target.wants/zuno-platform.service"
 ln -sf ../zuno-login.socket "$r/etc/systemd/system/sockets.target.wants/zuno-login.socket"
 chroot "$r" systemd-analyze verify zuno-login.socket zuno-login@.service zuno-session.service zuno-app.service zuno-portal.service zuno-platform.service > "$E/$a-unit-verify.txt" 2>&1
 cp "$r/etc/passwd" "$E/$a-passwd.txt";cp "$r/etc/group" "$E/$a-group.txt"
 find "$r/etc/systemd/system" -maxdepth 2 -type l -printf '%P -> %l\n' > "$E/$a-unit-links.txt"
 mksquashfs "$r" "$D/root-v1.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress
 cleanup;trap - EXIT
 python3 scripts/record_m9_payload.py "$D" v1
 echo 0 > "$E/$a-payload-ready.exit"
done
echo A22_ROOTS_READY
