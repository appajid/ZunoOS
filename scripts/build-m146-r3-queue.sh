#!/bin/bash
set -euo pipefail
E=evidence/m14.6-r3;common=build/m146-r3-common;test ! -e "$common";mkdir -p "$common/pkg/DEBIAN" "$common/pkg/etc/zunoos"
printf 'Package: zuno-session-bus-policy\nVersion: 0.14.6+qa2\nArchitecture: all\nMaintainer: ZunoOS Development\nDescription: Bounded app desktop message bus policy\n' > "$common/pkg/DEBIAN/control"
install -m644 config/session-bus-policy/session-bus-r2.conf "$common/pkg/etc/zunoos/session-bus.conf"
dpkg-deb --root-owner-group --build "$common/pkg" "$common/zuno-session-bus-policy_0.14.6+qa2_all.deb"
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
 if bash scripts/prepare-m146-r3-stage.sh "$a" > "$E/$a-prepare.log" 2>&1 && bash scripts/build-m146-r3-payloads.sh "$a" > "$E/$a-payloads.log" 2>&1;then echo 0 > "$E/$a-payloads-ready.exit";else echo $? > "$E/$a-payloads-ready.exit";exit 1;fi
 until [ -f "$E/$a-runtime.exit" ];do sleep 5;done
 [ "$(cat "$E/$a-runtime.exit")" = 0 ]
done
