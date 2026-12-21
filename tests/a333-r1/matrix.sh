#!/bin/sh
set -eu
exe=/usr/lib/zunoos/zuno-trust-qa
tmp=$(mktemp -d /run/a333-matrix-XXXXXX);bound=0
policy=/usr/lib/zunoos/a332
cleanup(){ [ "$bound" = 0 ] || umount "$policy";rm -rf "$tmp"; }
trap cleanup EXIT
hashes(){ for p in /dev/vda4 /dev/vda5 /boot-state/grub/grubenv;do sha256sum "$p";done; }
hashes > "$tmp/before"
select_policy(){
 [ "$bound" = 0 ] || { umount "$policy";bound=0; }
 src=/state/inbox/policies/$1
 if [ "$1" = broken ];then
  src=$tmp/broken;mkdir "$src";cp /state/inbox/policies/root-new/* "$src/";rm "$src/fresh.crl.pem"
 fi
 mount --bind "$src" "$policy";bound=1
 mount -o remount,bind,ro "$policy"
}
row(){
 view=$1;policyname=$2;kind=$3;name=$4;expected=$5;shift 5
 select_policy "$policyname"
 set +e;timeout 45 "$exe" "$kind" "$name" > "$tmp/out" 2> "$tmp/err";r=$?;set -e
 o=$(base64 -w0 "$tmp/out");e=$(base64 -w0 "$tmp/err")
 printf 'A333_ROW %s %s %s %s %s %s %s\n' "$view" "$kind" "$name" "$expected" "$r" "${o:--}" "${e:--}"
 [ "$r" = "$expected" ]
}
row leaf-overlap overlap index old 0
row leaf-overlap overlap index new 0
row leaf-overlap overlap index rootnew 2
row leaf-overlap overlap bundle old 0
row leaf-overlap overlap bundle new 0
row leaf-overlap overlap bundle rootnew 2
row active-retired retired index old 2
row active-retired retired index new 0
row active-retired retired index restored 0
row active-retired retired index restored-issued 0
row active-retired retired bundle old 2
row active-retired retired bundle new 0
row active-retired retired bundle restored 0
row active-retired retired bundle restored-issued 0
row fallback-stale overlap index old 0
row fallback-stale overlap index new 0
row fallback-converged retired index old 2
row fallback-converged retired index new 0
row independent-bootstrap bootstrap bootstrap approved 0
row independent-bootstrap bootstrap bootstrap compromised-root 2
row independent-bootstrap bootstrap bootstrap unsigned 2
row independent-bootstrap bootstrap bootstrap tampered 2
row independent-bootstrap bootstrap bootstrap wrong-role 2
row independent-bootstrap bootstrap bootstrap wrong-arch 2
row independent-bootstrap bootstrap bootstrap wrong-source 2
row rescue-role rescue rescue rescue-approved 0
row rescue-role rescue rescue rescue-update-signer 2
row rescue-role rescue rescue approved 2
row root-retired root-new index rootnew 0
row root-retired root-new bundle rootnew 0
row root-retired root-new index old 2
row root-retired root-new index new 2
row root-retired root-new bundle new 2
row incomplete-candidate broken index rootnew 2
row retained-root-policy root-new index rootnew 0
row old-policy-snapshot-limit retired index new 0
row old-policy-snapshot-limit retired index rootnew 2
row rescue-rejects-update-role rescue rescue new 2
row rescue-rejects-update-role rescue rescue rootnew 2
row bootstrap-anchor-under-update-policy overlap bootstrap compromised-root 2
row bootstrap-anchor-under-update-policy overlap bootstrap approved 0
for pair in retired:old root-new:old root-new:new;do
 pol=${pair%:*};n=${pair#*:};select_policy "$pol";systemctl stop rauc.service
 cp "/state/inbox/bundles/$n.raucb" "$tmp/refusal.raucb";chmod 600 "$tmp/refusal.raucb"
 set +e;timeout 45 rauc install "$tmp/refusal.raucb" > "$tmp/out" 2> "$tmp/err";r=$?;set -e
 test "$r" != 0;test "$r" != 127;test "$r" != 124
 cat "$tmp/out" "$tmp/err" > "$tmp/report";grep -Ei 'signature|certificate|verification' "$tmp/report" >/dev/null
 if grep -Ei 'unsafe|permission denied|not found|could not connect' "$tmp/report" >/dev/null;then exit 1;fi
 o=$(base64 -w0 "$tmp/out");e=$(base64 -w0 "$tmp/err")
 printf 'A333_ROW actual-install-refusal bundle %s-%s nonzero %s %s %s\n' "$pol" "$n" "$r" "${o:--}" "${e:--}"
done
systemctl stop rauc.service
[ "$bound" = 0 ] || { umount "$policy";bound=0; }
hashes > "$tmp/after";cmp "$tmp/before" "$tmp/after"
while read -r h p;do printf 'A333_BEFORE %s %s\n' "$h" "$p";done < "$tmp/before"
while read -r h p;do printf 'A333_AFTER %s %s\n' "$h" "$p";done < "$tmp/after"
peak=$(cat /sys/fs/cgroup/system.slice/zuno-abqa.service/memory.peak);printf 'A333_QA_OBSERVER_PEAK_BYTES %s\n' "$peak"
echo A333_MATRIX_COMPLETE
