#!/bin/bash
set -euo pipefail
E=evidence/m14.5-r2;common=build/m145-r2-common;test ! -e "$common";mkdir -p "$common/pkg/DEBIAN" "$common/pkg/etc/systemd/system/zuno-session.service.d"
printf 'Package: zuno-session-lifecycle\nVersion: 0.14.5+qa1\nArchitecture: all\nMaintainer: ZunoOS Development\nDescription: Disposable compositor runtime and protected lock state\n' > "$common/pkg/DEBIAN/control"
install -m644 config/session-lifecycle/guard.service "$common/pkg/etc/systemd/system/zuno-session-guard.service"
install -m644 config/session-lifecycle/session.conf "$common/pkg/etc/systemd/system/zuno-session.service.d/zz-m145-lifecycle.conf"
dpkg-deb --root-owner-group --build "$common/pkg" "$common/zuno-session-lifecycle_0.14.5+qa1_all.deb"
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
 if bash scripts/prepare-m145-r2-stage.sh "$a" > "$E/$a-prepare.log" 2>&1 && bash scripts/build-m145-r2-payloads.sh "$a" > "$E/$a-payloads.log" 2>&1;then echo 0 > "$E/$a-payloads-ready.exit";else echo $? > "$E/$a-payloads-ready.exit";exit 1;fi
done
