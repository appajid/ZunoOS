#!/bin/bash
set -euo pipefail
E=evidence/m14.6-r2;L=$(losetup --find --show --read-only build/m146-r2-stage-arm64/stage.img);r=$(mktemp -d)
cleanup(){
 python3 - "$r" <<'PY'
import os,signal,sys,time
from pathlib import Path
r=sys.argv[1]
for p in Path('/proc').glob('[0-9]*'):
 try:
  if os.readlink(p/'root')==r:os.kill(int(p.name),signal.SIGTERM)
 except (OSError,ProcessLookupError):pass
PY
 sleep 1
 for n in tmp run '';do mountpoint -q "$r/${n}" && umount "$r/${n}" || :;done
 losetup -d "$L";rmdir "$r"
};trap cleanup EXIT
mount -o ro,noload "$L" "$r"
mount -t tmpfs tmpfs "$r/run";mount -t tmpfs tmpfs "$r/tmp"
mkdir -p "$r/run/zuno-bus";chown 996:988 "$r/run/zuno-bus";chmod 750 "$r/run/zuno-bus"
chroot --userspec=996:988 "$r" /usr/bin/dbus-daemon --nofork --nopidfile --config-file=/etc/zunoos/session-bus.conf > "$E/broker-daemon.log" 2>&1 &
for n in $(seq 1 100);do [ ! -S "$r/run/zuno-bus/bus" ] || break;sleep .1;done
for method in address get getall;do
 case "$method" in
 address) args=(org.a11y.Bus GetAddress);;
 get) args=(org.freedesktop.DBus.Properties Get ss org.a11y.Status IsEnabled);;
 getall) args=(org.freedesktop.DBus.Properties GetAll s org.a11y.Status);;
 esac
 set +e
 timeout 10 chroot --userspec=993:988 "$r" /usr/bin/busctl --address=unix:path=/run/zuno-bus/bus --timeout=5 call org.a11y.Bus /org/a11y/bus "${args[@]}" > "$E/broker-$method.reply" 2>&1
 rc=$?;set -e;echo "$method rc=$rc";cat "$E/broker-$method.reply"
done
cleanup;trap - EXIT
