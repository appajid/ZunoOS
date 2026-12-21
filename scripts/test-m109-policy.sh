#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
for entry in zuno:996 zuno-app:993;do name=${entry%:*};uid=${entry#*:};chroot "$sdk" getent passwd "$name" >/dev/null || chroot "$sdk" useradd -M -u "$uid" -s /usr/sbin/nologin "$name";done
sed 's@/run/zuno-bus/bus@/tmp/m109-policy-bus@g' config/desktop/session-bus.conf > "$sdk/tmp/m109-policy.conf"
cp tests/m10.9/client.cpp "$sdk/tests-notifications-m109/client.cpp"
chroot "$sdk" sh -c '
set -eu
DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/m109-policy-bus;export DBUS_SESSION_BUS_ADDRESS
rm -f /tmp/m109-policy-bus
/usr/bin/dbus-daemon --nofork --nopidfile --config-file=/tmp/m109-policy.conf & bus=$!
trap "kill $bus ${server:-}; wait || :" EXIT
for i in $(seq 1 50);do test ! -S /tmp/m109-policy-bus || break;sleep .1;done
runuser -u zuno -- /tmp/m109-server & server=$!
sleep 1
runuser -u zuno-app -- /tmp/m109-client
if runuser -u nobody -- dbus-send --session --print-reply --dest=org.freedesktop.Notifications /org/freedesktop/Notifications org.freedesktop.Notifications.GetCapabilities;then echo M109_UNAUTHORIZED_USER_FAIL;exit 1;fi
kill "$server";wait "$server" || :
echo M109_POLICY_VERIFIED
'
