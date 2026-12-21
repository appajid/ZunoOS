#!/bin/sh
# Serialize writes to the test image's own evidence partition.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] && [ "$(cat /etc/zunoos-m8-diagnostic 2>/dev/null)" = experimental-test-media-only ] || exit 64
[ "$#" = 1 ] || exit 2
case "$1" in /var/log/zuno-hardware/*.log) ;; *) exit 2;;esac
[ -f "$1" ] && [ ! -L "$1" ] || exit 2
mkdir -p /run/zuno-controls
umask 077
exec 9>/run/zuno-controls/evidence.lock
flock -x 9
mountpoint -q /mnt/zuno-evidence || mount /mnt/zuno-evidence
mkdir -p /mnt/zuno-evidence/zunoos-m8
cp -- "$1" /mnt/zuno-evidence/zunoos-m8/
sync
