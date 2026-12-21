#!/bin/sh
# Install only into an offline root based on the reviewed 1.3.16 service.
set -eu
root=$(cd "${1:?expected an offline root directory}" && pwd -P)
test "$root" != /
src=$(dirname "$0")
unit=etc/systemd/system/zuno-update-health.service
drop=zuno-update-health.service.d/20-rauc-ready.conf
(
  cd "$root"
  echo "25633ece6b3a25f67971dc02732ab7128f047a26b72367b55ea69cc0129c8b70  $unit" | sha256sum -c -
  grep -Fxq 'Type=dbus' usr/lib/systemd/system/rauc.service
  grep -Fxq 'BusName=de.pengutronix.rauc' usr/lib/systemd/system/rauc.service
  test -x usr/bin/timeout
  test -x usr/bin/systemctl
  test ! -L "$unit.d"
  test ! -e "etc/systemd/system/$drop"
  test ! -L "etc/systemd/system/$drop"
)
install -D -m0644 "$src/$drop" "$root/etc/systemd/system/$drop"
cmp "$src/$drop" "$root/etc/systemd/system/$drop"
