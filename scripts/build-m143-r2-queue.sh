#!/bin/bash
set -euo pipefail
E=evidence/m14.3-r2
common=build/m143-r2-common;test ! -e "$common";mkdir -p "$common/pkg/DEBIAN"
printf 'Package: zuno-session-isolation\nVersion: 0.14.3+qa1\nArchitecture: all\nMaintainer: ZunoOS Development\nDescription: Private runtime folders and scoped Settings display endpoint\n' > "$common/pkg/DEBIAN/control"
for pair in 'session zuno-session' 'app zuno-app';do read -r src unit <<< "$pair";mkdir -p "$common/pkg/etc/systemd/system/$unit.service.d";install -m644 "config/session-isolation/$src.conf" "$common/pkg/etc/systemd/system/$unit.service.d/zz-m143-runtime.conf";done
dpkg-deb --root-owner-group --build "$common/pkg" "$common/zuno-session-isolation_0.14.3+qa1_all.deb"
for a in arm64 amd64;do
 if bash scripts/prepare-m143-r2-stage.sh "$a" > "$E/$a-prepare.log" 2>&1 && bash scripts/build-m143-r2-payloads.sh "$a" > "$E/$a-payloads.log" 2>&1;then echo 0 > "$E/$a-payloads-ready.exit";else echo $? > "$E/$a-payloads-ready.exit";exit 1;fi
done
echo M143_PAYLOADS_COMPLETE
