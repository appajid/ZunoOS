#!/bin/sh
set -u
echo A22_HEALTH_DIAGNOSTIC_BEGIN
for n in $(seq 1 100);do systemctl is-active --quiet dbus.service && break;sleep .1;done
/usr/bin/zuno-app-runtime verify;echo A22_BUILTIN_VERIFY_EXIT=$?
/usr/bin/busctl call org.zunoos.Platform1 /org/zunoos/Platform1 org.zunoos.Platform1 Ping;echo A22_PLATFORM_PING_EXIT=$?
if test "$(cat /state/user/persistence-token)" = ZUNO_M9_PERSISTENT_DATA_V1 && test "$(cat /state/schema)" = 1;then echo A22_PERSISTENT_DATA_PASS;else echo A22_PERSISTENT_DATA_FAIL;fi
cat /etc/zunoos-desktop-profile
readlink -f /opt/zuno/apps/org.zunoos.Settings/1
ls -ld /opt/zuno/apps/org.zunoos.Settings/1 /usr/lib/zunoos/settings
for p in /opt/zuno/apps/org.zunoos.Settings/1 /usr/lib/zunoos/settings;do grep '^sha256=' "$p/manifest";sha256sum "$p/zuno-settings";done
systemctl show zuno-platform.service --property=ActiveState --property=MainPID
journalctl -b -u zuno-update-health.service --no-pager -n30 -ocat
journalctl -b -u zuno-session.service --no-pager -n30 -ocat
echo A22_HEALTH_DIAGNOSTIC_END
port=/dev/virtio-ports/org.zunoos.test
exec 3<>"$port"
while IFS= read -r cmd <&3;do case "$cmd" in SHUTDOWN) sync;systemctl poweroff;;esac;done
