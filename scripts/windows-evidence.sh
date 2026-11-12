#!/bin/sh
# Privileged collector only; Windows code runs in the restricted nonroot unit.
set -eu
export LC_ALL=C
fail(){ printf 'M7_ERROR collector-%s\n' "$1";exit 1; }
grep -qw zuno.m7=verify /proc/cmdline || { printf 'M7_COLLECTOR_DISABLED\n';exit 0; }
seen(){ journalctl -b --no-pager -o cat -u zuno-windows-test.service -u zuno-session.service | grep -q "$1"; }
wait_seen(){ n=0;until seen "$1";do n=$((n+1));[ "$n" -lt 600 ] || fail "wait-$1";sleep .5;done; }
sample(){ phase=$1;for i in 1 2 3;do printf '%s_SAMPLE_BEGIN=%s uptime=%s\n' "$phase" "$i" "$(cut -d ' ' -f 1 /proc/uptime)";cat /proc/meminfo /proc/stat;printf '%s_SAMPLE_END=%s\n' "$phase" "$i";[ "$i" = 3 ] || sleep 5;done; }
pss(){
 phase=$1;total=0;count=0
 for p in /proc/[0-9]*;do
  [ -r "$p/status" ] || continue
  if grep -q '^Uid:[[:space:]]*992[[:space:]]' "$p/status";then
   count=$((count+1));printf 'M7_PROCESS phase=%s pid=%s comm=%s\n' "$phase" "${p##*/}" "$(cat "$p/comm")"
   grep -E '^(Uid|Gid|VmRSS|Threads|NoNewPrivs|CapEff):' "$p/status"
   cat "$p/smaps_rollup"
   v=$(awk '$1=="Pss:"{print $2}' "$p/smaps_rollup");total=$((total+v));printf 'M7_PROCESS_END\n'
   if [ "$(cat "$p/comm")" = 7zFM.exe ];then
    grep -q winewayland "$p/maps" || fail not-wayland-driver
    printf 'M7_NATIVE_WAYLAND pid=%s\n' "${p##*/}"
   fi
  fi
 done
 printf 'M7_COMPAT_PSS phase=%s processes=%s kib=%s\n' "$phase" "$count" "$total"
}
printf 'M7_GUEST arch=%s\n' "$(uname -m)"
wait_seen 'ZUNO_M6 FRAME .* width=720 height=480'
[ ! -e /var/lib/zuno-windows/prefix ] || fail dirty-prefix
[ -f /var/lib/zuno-documents/welcome.txt ] || fail missing-native-document
install -d -o zuno-app -g zuno-app -m700 /var/lib/zuno-app
printf '0\n' > /var/lib/zuno-app/state
chown zuno-app:zuno-app /var/lib/zuno-app/state
chmod 600 /var/lib/zuno-app/state
printf 'M7_PROTECTED_INPUTS_EXIST document=1 native_state=1\n'
printf 'M7_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
sleep 30;sample M7
systemctl start zuno-windows-test.service
wait_seen M7_INSTALLED
prefix=/var/lib/zuno-windows/prefix
printf 'M7_INSTALLED_FILES_BEGIN\n'
for f in 7zFM.exe 7z.exe Uninstall.exe;do
 sha256sum "$prefix/drive_c/7-Zip/$f"
 # DOS e_lfanew + PE signature/machine are independently checked in host audit.
 offset=$(od -An -tu4 -j60 -N4 "$prefix/drive_c/7-Zip/$f" | tr -d ' ');hex=$(od -An -tx1 -j"$offset" -N6 "$prefix/drive_c/7-Zip/$f" | tr -d ' \n');printf 'M7_PE_HEADER file=%s offset=%s hex=%s\n' "$f" "$offset" "$hex"
done
printf 'M7_INSTALLED_FILES_END\n'
printf 'M7_APP_KIB=%s\n' "$(du -sk "$prefix/drive_c/7-Zip" | cut -f1)"
wait_seen M7_GUI_LAUNCH
printf 'M7_WARM_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
sleep 10;sample M7_WARM;pss warm
printf 'M7_PREFIX_KIB=%s\n' "$(du -sk "$prefix" | cut -f1)"
main=$(systemctl show zuno-windows-test.service -p MainPID --value)
[ "$(readlink /proc/$main/ns/net)" != "$(readlink /proc/1/ns/net)" ] || fail shared-network
[ "$(readlink /proc/$main/ns/mnt)" != "$(readlink /proc/1/ns/mnt)" ] || fail shared-mount
systemctl show zuno-windows-test.service -p User -p PrivateNetwork -p PrivateTmp -p ProtectSystem -p ProtectHome -p NoNewPrivileges -p RestrictAddressFamilies -p InaccessiblePaths -p MemoryMax -p TasksMax
printf 'M7_NAMESPACE_ISOLATION_OK\nM7_INPUT_BEGIN\n'
wait_seen M7_SAVED
wait_seen M7_ROUNDTRIP_OK
wait_seen M7_REOPEN_LAUNCH
printf 'M7_REOPEN_READY\n'
wait_seen M7_REOPEN_CLOSED
printf 'M7_ARCHIVE_BASE64_BEGIN\n';base64 "$prefix/drive_c/work/result.zip";printf 'M7_ARCHIVE_BASE64_END\n'
sha256sum "$prefix/drive_c/work/sample.txt" "$prefix/drive_c/extracted/sample.txt" "$prefix/drive_c/work/result.zip"
touch /run/zuno-windows/uninstall
wait_seen M7_UNINSTALLED
n=0;while systemctl is-active --quiet zuno-windows-test.service;do n=$((n+1));[ "$n" -lt 100 ] || fail service-stop;sleep .1;done
[ "$(systemctl show zuno-windows-test.service -p Result --value)" = success ] || fail service-result
for f in 7zFM.exe 7z.exe 7z.dll Uninstall.exe;do [ ! -e "$prefix/drive_c/7-Zip/$f" ] || fail leftover-app;done
[ ! -e "$prefix/dosdevices/z:" ] || fail z-drive-restored
printf 'M7_USER_DATA_PRESERVED archive_sha256=%s\n' "$(sha256sum "$prefix/drive_c/work/result.zip" | cut -d ' ' -f1)"
printf 'M7_UNINSTALL_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
sleep 10;sample M7_UNINSTALL;pss uninstall
printf 'M7_RESIDUAL_PREFIX_KIB=%s\n' "$(du -sk "$prefix" | cut -f1)"
# Keep user data outside the prefix before this explicit test-only reset.
mkdir -p -m700 /var/lib/zuno-windows/saved
chown zuno-windows:zuno-windows /var/lib/zuno-windows/saved
mv "$prefix/drive_c/work/sample.txt" "$prefix/drive_c/work/result.zip" /var/lib/zuno-windows/saved/
rm -rf -- /var/lib/zuno-windows/prefix
[ ! -e /var/lib/zuno-windows/prefix ] || fail prefix-reset
[ -s /var/lib/zuno-windows/saved/result.zip ] || fail saved-data-lost
printf 'M7_PREFIX_RESET_OK user_data=preserved\n'
printf 'M7_RECOVERY_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
sleep 10;sample M7_RECOVERY;pss recovery
for u in zuno-session zuno-platform zuno-portal;do systemctl is-active --quiet "$u.service" || fail "desktop-$u";done
systemctl show zuno-windows-test.service -p Result -p ExecMainStatus
printf 'M7_FAILED_UNITS_BEGIN\n';systemctl --failed --no-legend --no-pager;printf 'M7_FAILED_UNITS_END\nM7_WORKFLOW_END\n'
