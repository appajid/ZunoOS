#!/bin/sh
set -eu
export LC_ALL=C
# Verification commands and forced lifecycle changes are never used in ordinary boots.
grep -qw zuno.m5=verify /proc/cmdline || { printf 'M5_COLLECTOR_DISABLED\n'; exit 0; }
fail(){ printf 'M5_ERROR %s\n' "$1"; exit 1; }
seen(){ journalctl -b --no-pager -o cat -u zuno-app.service -u zuno-picker.service -u zuno-portal.service | grep -q "$1"; }
wait_seen(){ n=0; until seen "$1"; do n=$((n+1)); [ "$n" -lt 300 ] || fail "wait-$1"; sleep .1; done; }
app_pid(){ systemctl show zuno-app.service -p MainPID --value; }
wait_app(){ n=0; while :; do pid=$(app_pid); if [ "$pid" -gt 1 ] && journalctl -b _PID="$pid" --no-pager -o cat | grep -q 'ZUNO_M5 FRAME '; then break; fi; n=$((n+1)); [ "$n" -lt 300 ] || fail frame; sleep .1; done; }
sample(){ phase=$1; i=1; while [ "$i" -le 3 ]; do printf '%s_SAMPLE_BEGIN=%s uptime=%s\n' "$phase" "$i" "$(cut -d ' ' -f 1 /proc/uptime)"; cat /proc/meminfo /proc/stat; printf '%s_SAMPLE_END=%s\n' "$phase" "$i"; i=$((i+1)); [ "$i" -gt 3 ] || sleep 5; done; }
pss(){
 phase=$1
 for unit in zuno-app zuno-platform zuno-portal zuno-session; do
  pid=$(systemctl show "$unit.service" -p MainPID --value); [ "$pid" -gt 1 ] || fail "missing-$unit"
  printf 'M5_PROCESS phase=%s role=%s pid=%s\n' "$phase" "$unit" "$pid"
  grep -E '^(Uid|Threads):' "/proc/$pid/status";grep '^Pss:' "/proc/$pid/smaps_rollup";printf 'M5_PROCESS_END\n'
 done
}
stopped(){ pid=$1; [ ! -e "/proc/$pid" ] || fail old-pid-alive; [ "$(app_pid)" = 0 ] || fail app-still-active; systemctl is-active --quiet zuno-session.service || fail compositor-gone; }
printf 'M5_GUEST arch=%s\n' "$(uname -m)"
wait_app
initial=$(app_pid)
printf 'M5_READY uptime=%s app_pid=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)" "$initial"
/usr/bin/zuno-app-runtime verify
/usr/bin/zuno-app-runtime install /usr/share/zuno/sample-bundle
if runuser -u zuno-denied -- /usr/bin/zuno-app-runtime launch; then fail unauthorized-lifecycle; fi
printf 'M5_LIFECYCLE_DENIED uid=%s\n' "$(id -u zuno-denied)"
for who in zuno-denied zuno-app; do
 for req in 'SELECT welcome.txt' 'OPEN 2' 'OPEN /var/lib/zuno-documents/private.txt'; do
  runuser -u "$who" -- /usr/bin/zuno-app-runtime probe "$req" || fail authorization
 done
done
runuser -u zuno-denied -- /usr/bin/zuno-app-runtime probe 'OPEN 1' || fail unauthorized-valid-open
runuser -u zuno -- /usr/bin/zuno-app-runtime probe 'SELECT private.txt' || fail outside-selection
# Rejected installs and tampered payloads must leave the installed app recoverable.
bad=$(mktemp -d /var/tmp/zuno-m5-contract.XXXXXX)
cp /usr/share/zuno/sample-bundle/manifest "$bad/manifest"
sed -i 's/permission=file.open.readonly/permission=file.write/' "$bad/manifest"
if /usr/bin/zuno-app-runtime install "$bad"; then fail bad-manifest-installed; fi
printf 'M5_CONTRACT_REJECTED permission\n'
rm "$bad/manifest"
ln -s /usr/share/zuno/sample-bundle/manifest "$bad/manifest"
if /usr/bin/zuno-app-runtime install "$bad"; then fail symlink-manifest-installed; fi
printf 'M5_CONTRACT_REJECTED symlink\n'
rm "$bad/manifest";rmdir "$bad"
installed=/opt/zuno/apps/org.zunoos.Settings/1/zuno-settings
mv "$installed" "$installed.original"
cp "$installed.original" "$installed"
printf corrupt >> "$installed"
if /usr/bin/zuno-app-runtime launch; then fail corrupt-payload-launched; fi
printf 'M5_CONTRACT_REJECTED digest\n'
rm "$installed";mv "$installed.original" "$installed"
/usr/bin/zuno-app-runtime verify
runuser -u zuno-app -- /usr/lib/zunoos/ipc-check basic || fail m4-protocol-regression
runuser -u zuno-denied -- /usr/lib/zunoos/ipc-check denied || fail m4-policy-regression
sleep 60
sample M5
pss idle
printf 'M5_INPUT_BEGIN\n'
wait_seen 'ZUNO_M5 FILE_READ opened=1 '
wait_seen 'M5_PORTAL_CANCEL'
ls -l /proc/"$(app_pid)"/fd
if ls -l /proc/"$(app_pid)"/fd | grep -q /var/lib/zuno-documents; then fail retained-document-fd; fi
printf 'M5_DOCUMENT_FDS_CLOSED phase=warm\n'
printf 'M5_WARM_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
sleep 10
sample M5_WARM
pss warm
printf 'M5_POST_INPUT_END\n'
/usr/bin/zuno-app-runtime stop
stopped "$initial"
[ "$(cat /var/lib/zuno-app/state)" = 1 ] || fail state-not-saved
/usr/bin/zuno-app-runtime restore
wait_app
restored=$(app_pid)
[ "$restored" != "$initial" ] || fail same-pid
journalctl -b _PID="$restored" --no-pager -o cat | grep -q 'ZUNO_M5 RESTORE opened=1 grant=none' || fail restore-state
printf 'M5_RESTORED old=%s new=%s state=1 grant=none\n' "$initial" "$restored"
# A pending picker request must be revoked when its app exits.
n=0
until [ "$(journalctl -b -u zuno-portal.service --no-pager -o cat | grep -c M5_PICKER_REQUEST)" -ge 3 ]; do n=$((n+1)); [ "$n" -lt 300 ] || fail pending-request; sleep .1; done
printf 'M5_PENDING_STOP\n'
/usr/bin/zuno-app-runtime stop
stopped "$restored"
wait_seen 'M5_PORTAL_REVOKED client-exit'
systemctl is-active --quiet zuno-picker.service && fail picker-survived-revoke
for i in 1 2 3; do
 /usr/bin/zuno-app-runtime restore
 wait_app
 p=$(app_pid)
 /usr/bin/zuno-app-runtime stop
 stopped "$p"
 printf 'M5_CYCLE n=%s pid=%s cleaned=1\n' "$i" "$p"
done
/usr/bin/zuno-app-runtime restore
wait_app
printf 'M5_FINAL_RESTORED pid=%s state=%s\n' "$(app_pid)" "$(cat /var/lib/zuno-app/state)"
wait_seen 'ZUNO_M5 FILE_READ opened=2 '
printf 'M5_RECOVERY_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
sleep 10
sample M5_RECOVERY
pss recovery
if ls -l /proc/"$(app_pid)"/fd | grep -q /var/lib/zuno-documents; then fail retained-document-fd; fi
printf 'M5_DOCUMENT_FDS_CLOSED phase=recovery\n'
[ "$(cat /var/lib/zuno-app/state)" = 2 ] || fail final-state
printf 'M5_FAILED_UNITS_BEGIN\n';systemctl --failed --no-legend --no-pager;printf 'M5_FAILED_UNITS_END\n'
printf 'M5_RECOVERY_END\n'
n=0
while systemctl is-active --quiet zuno-app.service; do n=$((n+1)); [ "$n" -lt 300 ] || fail logout; sleep .1; done
systemctl is-active --quiet zuno-session.service || fail session-exited
systemctl is-active --quiet zuno-portal.service || fail portal-exited
systemctl show zuno-app.service -p ActiveState -p Result -p ExecMainStatus
printf 'M5_LOGOUT_CHECK_END\n'
