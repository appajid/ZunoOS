#!/bin/sh
set -eu
address=unix:path=/run/zuno-bus/bus
buspid=$(systemctl show -p MainPID --value zuno-session-bus.service)
test "$buspid" -gt 0
work=$(mktemp -d)
cleanup(){ rc=$?;if [ "$rc" -ne 0 ];then echo "M146_BUS_HELPER_FAILURE rc=$rc";for f in "$work"/*;do [ ! -f "$f" ] || { echo "M146_REPLY ${f##*/}";cat "$f"; };done;fi;rm -rf "$work"; }
trap cleanup EXIT
call(){ user=$1;shift;timeout 8 runuser -u "$user" -- busctl --address="$address" --timeout=5 call "$@"; }
deny(){ label=$1;shift;set +e;call zuno-app "$@" > "$work/out" 2>&1;rc=$?;set -e
 test "$rc" -ne 0;test "$rc" -ne 124
 grep -Eiq 'AccessDenied|Access denied|Rejected send message|is not allowed to own.*security policies' "$work/out"
 echo "M146_BUS_DENIED $label"
}
N=org.freedesktop.Notifications;P=/org/freedesktop/Notifications
D=org.freedesktop.DBus;DP=/org/freedesktop/DBus
call zuno-app "$N" "$P" "$N" GetCapabilities > "$work/caps";grep -q '^as ' "$work/caps"
call zuno-app "$N" "$P" "$N" GetServerInformation > "$work/info";grep -q '^ssss ' "$work/info"
call zuno-app org.a11y.Bus /org/a11y/bus org.a11y.Bus GetAddress > "$work/a11y"
grep -Fq 'unix:path=/run/zuno-a11y/bus' "$work/a11y"
call zuno-app org.a11y.Bus /org/a11y/status org.freedesktop.DBus.Properties Get ss org.a11y.Status IsEnabled > "$work/status";grep -q '^v b ' "$work/status"
call zuno-app org.a11y.Bus /org/a11y/status org.freedesktop.DBus.Properties GetAll s org.a11y.Status > "$work/status-all";grep -q '^a{sv} ' "$work/status-all"
echo M146_DISCOVERY_ALLOWED
call zuno-app "$N" "$P" org.freedesktop.DBus.Peer Ping > /dev/null
deny notification-extra-member "$N" "$P" org.zunoos.Private Reset
deny monitor "$D" "$DP" org.freedesktop.DBus.Monitoring BecomeMonitor asu 0 0
deny activation-environment "$D" "$DP" "$D" UpdateActivationEnvironment 'a{ss}' 1 ZUNO_M146_REJECTED denied
deny reload "$D" "$DP" "$D" ReloadConfig
deny own-name "$D" "$DP" "$D" RequestName su org.zunoos.M146Forbidden 4
for account in zuno-app zuno;do
 timeout 10 runuser -u "$account" -- env DBUS_SESSION_BUS_ADDRESS="$address" /usr/lib/zunoos/qa/notify-owner-m146-r4
done
call zuno-app "$N" "$P" "$N" GetCapabilities > /dev/null
test "$(systemctl show -p MainPID --value zuno-session-bus.service)" = "$buspid"
echo M146_TRUSTED_NOTIFICATION_CLOSE_VERIFIED
echo M146_BUS_POLICY_VERIFIED
