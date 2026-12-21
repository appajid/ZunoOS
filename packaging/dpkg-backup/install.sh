#!/bin/sh
set -eu
root=${1:?expected mounted image root}
test "$root" != /
test -f "$root/usr/lib/systemd/system/dpkg-db-backup.service"
src=$(dirname "$0")
install -D -m 0644 "$src/state.conf" "$root/etc/systemd/system/dpkg-db-backup.service.d/state.conf"
install -D -m 0644 "$src/zuno-dpkg-backup.conf" "$root/usr/lib/tmpfiles.d/zuno-dpkg-backup.conf"
