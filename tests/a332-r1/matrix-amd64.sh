#!/bin/sh
set -eu
exe=/usr/lib/zunoos/zuno-trust-qa
tmp=$(mktemp -d /run/a332-matrix-XXXXXX)
saved=;shadow=/run/rauc/system.conf
cleanup(){ [ -z "$saved" ] || date -u -s "@$saved" >/dev/null;rm -f "$shadow";rm -rf "$tmp"; }
trap cleanup EXIT
hashes(){ for p in /dev/vda4 /dev/vda5 /boot-state/grub/grubenv;do sha256sum "$p";done; }
hashes > "$tmp/before"
row(){
 kind=$1;name=$2;profile=$3;expected=$4;shift 4
 set +e;timeout 45 "$@" > "$tmp/out" 2> "$tmp/err";r=$?;set -e
 o=$(base64 -w0 "$tmp/out");e=$(base64 -w0 "$tmp/err")
 printf 'A332_ROW %s %s %s %s %s %s %s\n' "$kind" "$name" "$profile" "$expected" "$r" "${o:--}" "${e:--}"
 [ "$r" = "$expected" ]
}
row index good fresh 0 "$exe" index good fresh
row index newer fresh 0 "$exe" index newer fresh
row index payload-tamper fresh 2 "$exe" index payload-tamper fresh
row index alpha fresh 2 "$exe" index alpha fresh
row index dev fresh 2 "$exe" index dev fresh
row index rescue fresh 2 "$exe" index rescue fresh
row index qualification fresh 2 "$exe" index qualification fresh
row index badpurpose fresh 2 "$exe" index badpurpose fresh
row index weak fresh 2 "$exe" index weak fresh
row index expired fresh 2 "$exe" index expired fresh
row index future fresh 2 "$exe" index future fresh
row index revoked fresh 2 "$exe" index revoked fresh
row index sha1 fresh 2 "$exe" index sha1 fresh
row index attached fresh 2 "$exe" index attached fresh
row index arch fresh 2 "$exe" index arch fresh
row index role fresh 2 "$exe" index role fresh
row index domain fresh 2 "$exe" index domain fresh
row index schema fresh 2 "$exe" index schema fresh
row index old fresh 2 "$exe" index old fresh
row index traversal fresh 2 "$exe" index traversal fresh
row index unknown fresh 2 "$exe" index unknown fresh
row index size fresh 2 "$exe" index size fresh
row index source fresh 2 "$exe" index source fresh
row index duplicate fresh 2 "$exe" index duplicate fresh
row index trailing fresh 2 "$exe" index trailing fresh
row index index-tamper fresh 2 "$exe" index index-tamper fresh
row index crl-stale stale 2 "$exe" index crl-stale stale
row index crl-missing missing 2 "$exe" index crl-missing missing
row index crl-invalid invalid 2 "$exe" index crl-invalid invalid
row index oversize fresh 2 "$exe" index oversize fresh
row bundle good fresh 0 "$exe" bundle good fresh
row bundle newer fresh 0 "$exe" bundle newer fresh
row bundle alpha fresh 2 "$exe" bundle alpha fresh
row bundle dev fresh 2 "$exe" bundle dev fresh
row bundle qualification fresh 2 "$exe" bundle qualification fresh
row bundle rescue fresh 2 "$exe" bundle rescue fresh
row bundle badpurpose fresh 2 "$exe" bundle badpurpose fresh
row bundle revoked fresh 2 "$exe" bundle revoked fresh
row bundle expired fresh 2 "$exe" bundle expired fresh
row bundle future fresh 2 "$exe" bundle future fresh
row bundle wrong-arch fresh 2 "$exe" bundle wrong-arch fresh
row bundle old fresh 2 "$exe" bundle old fresh
row bundle hooks fresh 2 "$exe" bundle hooks fresh
row bundle tamper fresh 2 "$exe" bundle tamper fresh
row bundle good stale 2 "$exe" bundle good stale
row bundle good missing 2 "$exe" bundle good missing
row bundle good invalid 2 "$exe" bundle good invalid
row bundle payload-tamper fresh 2 "$exe" bundle payload-tamper fresh
row bundle sha1 fresh 2 "$exe" bundle sha1 fresh
row bundle weak fresh 2 "$exe" bundle weak fresh
row arguments bypass fresh 2 "$exe" index good --no-verify
row arguments traversal fresh 2 "$exe" index ../good
row arguments extra fresh 2 "$exe" index good fresh --ignore-version-limit
saved=$(date +%s);date -u -s '1970-01-02 00:00:00' >/dev/null
row invalid-guest-clock good fresh 2 "$exe" index good
grep 'clock-outside' "$tmp/err" >/dev/null
date -u -s "@$saved" >/dev/null;saved=
mkdir -p /run/rauc;test ! -e "$shadow"
printf '[keyring]\npath=/not-a-trust-store\ncheck-purpose=any\n' > "$shadow"
row config-shadow good fresh 0 "$exe" bundle good
row config-shadow dev fresh 2 "$exe" bundle dev
rm "$shadow"
for n in tamper dev alpha qualification rescue revoked badpurpose expired future wrong-arch old;do
 cp "/state/inbox/bundles/$n.raucb" "$tmp/refusal.raucb";chmod 600 "$tmp/refusal.raucb"
 set +e;timeout 45 /usr/bin/rauc install "$tmp/refusal.raucb" > "$tmp/out" 2> "$tmp/err";r=$?;set -e
 test "$r" != 0;test "$r" != 127;test "$r" != 124
 cat "$tmp/out" "$tmp/err" > "$tmp/report"
 grep -Ei 'signature|certificate|compatible|version|verification' "$tmp/report" >/dev/null
 if grep -Ei 'unsafe|permission denied|not found|could not connect' "$tmp/report" >/dev/null;then exit 1;fi
 o=$(base64 -w0 "$tmp/out");e=$(base64 -w0 "$tmp/err")
 printf 'A332_ROW actual-rauc-install-refusal %s fresh nonzero %s %s %s\n' "$n" "$r" "${o:--}" "${e:--}"
done
systemctl stop rauc.service
hashes > "$tmp/after";cmp "$tmp/before" "$tmp/after"
while read -r h p;do printf 'A332_BEFORE %s %s\n' "$h" "$p";done < "$tmp/before"
while read -r h p;do printf 'A332_AFTER %s %s\n' "$h" "$p";done < "$tmp/after"
printf 'A332_QA_OBSERVER_PEAK_BYTES ';cat /sys/fs/cgroup/system.slice/zuno-abqa.service/memory.peak
printf 'A332_MATRIX_COMPLETE count=67\n'
