#!/bin/sh
set -eu
up=/usr/lib/zunoos/zuno-update
tmp=$(mktemp -d /run/c1-admission-XXXXXX)
trap 'rm -f /run/rauc/system.conf;rm -rf "$tmp"' EXIT
hashes(){ for p in /dev/vda4 /dev/vda5 /boot-state/grub/grubenv;do sha256sum "$p";done; }
hashes > "$tmp/before"
grep ' A ready$' /state/rauc/update-receipt >/dev/null
"$up" stage good.raucb > "$tmp/caller" 2>&1 & caller=$!
end=$(( $(date +%s) + 1800 ));helper=;worker=
while [ -z "$helper" ];do
 test "$(date +%s)" -lt "$end"
 worker=$(systemctl show --value -p MainPID zuno-update-install.service)
 if [ "${worker:-0}" -gt 0 ] && [ -r "/proc/$worker/task/$worker/children" ];then
  for p in $(cat "/proc/$worker/task/$worker/children");do if [ "$(readlink "/proc/$p/exe" 2>/dev/null||:)" = /usr/lib/zunoos/zuno-trust ];then helper=$p;break;fi;done
 fi
 [ -n "$helper" ]||sleep .02
done
kill -STOP "$helper"
test "$(awk '{print $3}' "/proc/$helper/stat")" = T
invocation=$(systemctl show --value -p InvocationID zuno-update-install.service)
journalctl --no-pager -o cat "_SYSTEMD_INVOCATION_ID=$invocation" > "$tmp/log"
grep TRUST_VERIFY_BEGIN "$tmp/log" >/dev/null
if grep TRUST_VERIFIED "$tmp/log" >/dev/null;then exit 1;fi
receipt=$(cat /state/rauc/update-receipt);echo "$receipt"|grep ' A pending$' >/dev/null
set +e;timeout 15 "$up" stage foreign.raucb > "$tmp/concurrent" 2>&1;r=$?;set -e
test "$r" = 1;test "$(cat /state/rauc/update-receipt)" = "$receipt"
set +e;"$up" stage-status > "$tmp/pending" 2>&1;r=$?;set -e;test "$r" = 75
systemctl kill --signal=KILL --kill-whom=main zuno-update-install.service
end=$(( $(date +%s) + 45 ))
while [ -e "/proc/$helper/exe" ];do test "$(date +%s)" -lt "$end";sleep .1;done
while [ "$(systemctl show --value -p ActiveState zuno-update-install.service)" = deactivating ];do test "$(date +%s)" -lt "$end";sleep .1;done
set +e;wait "$caller";caller_rc=$?;"$up" stage-status > "$tmp/interrupted" 2>&1;r=$?;set -e
test "$caller_rc" != 0;test "$r" = 1;grep -i interrupted "$tmp/interrupted" >/dev/null
test "$(cat /state/rauc/update-receipt)" = "$receipt"
echo "C1_WORKER_LOSS_PASS receipt=$receipt helper_reaped=1 concurrent_refused=1 pending_not_ready=1"
set +e;"$up" stage ../good.raucb > "$tmp/path" 2>&1;r=$?;set -e;test "$r" = 1;test "$(cat /state/rauc/update-receipt)" = "$receipt";echo C1_PATH_REFUSED
mkdir -p /run/rauc;test ! -e /run/rauc/system.conf
sed 's@/usr/lib/zunoos/trust/update/keyring.pem@/etc/rauc/keyring.pem@;s@check-crl=true@check-crl=false@' /etc/rauc/system.conf > /run/rauc/system.conf
for name in signature-tamper revoked foreign badpurpose weak wrong-arch old-version hooks payload-tamper;do
 previous=$(cat /state/rauc/update-receipt)
 set +e;timeout 180 "$up" stage "$name.raucb" > "$tmp/case" 2>&1;r=$?;set -e
 test "$r" = 1;grep ' failed$' /state/rauc/update-receipt >/dev/null;test "$(cat /state/rauc/update-receipt)" != "$previous";test ! -e /state/rauc/local-candidate.raucb
 echo "C1_CASE $name exit=$r receipt=$(cat /state/rauc/update-receipt)"
done
rm /run/rauc/system.conf
echo C1_CONFIG_SHADOW_REFUSED
hashes > "$tmp/after";cmp "$tmp/before" "$tmp/after"
while read -r h p;do echo "C1_BEFORE $h $p";done < "$tmp/before"
while read -r h p;do echo "C1_AFTER $h $p";done < "$tmp/after"
echo C1_ADMISSION_MATRIX_COMPLETE
