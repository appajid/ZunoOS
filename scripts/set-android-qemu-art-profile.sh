#!/bin/sh
# Apply the optional Android runtime settings to an initialized 1.3.10 QEMU guest.
set -eu
case "${1-}" in
    enable|default) mode=$1 ;;
    *) echo "Usage: $0 enable|default" >&2; exit 64 ;;
esac
test "$(id -u)" = 0
test "$(uname -m)" = x86_64
test "$(systemd-detect-virt --vm)" = qemu
test "$(cat /usr/lib/zunoos/system-version)" = 1.3.10
test "$(systemctl show -p ActiveState --value zuno-android-settings.service)" = inactive
findmnt -n -M /state >/dev/null
cd /state/zuno-android
umask 077
tmp=$(mktemp -d .art-profile.XXXXXX)
trap 'rm -f "$tmp/waydroid.cfg" "$tmp/waydroid_base.prop"; rmdir "$tmp"' EXIT
for file in waydroid.cfg waydroid_base.prop; do
    test -s "$file"
    awk -v cfg="$([ "$file" = waydroid.cfg ] && echo 1 || echo 0)" -v mode="$mode" '
        BEGIN {
            values["dalvik.vm.jitthreshold"]="30000"
            values["dalvik.vm.heapstartsize"]="16m"
            active=!cfg
        }
        cfg && /^[[:space:]]*\[/ {
            active=($0 ~ /^[[:space:]]*\[properties\][[:space:]]*$/)
            if(active) {seen=1; print; if(mode=="enable") emit(); next}
        }
        active {
            key=$0; sub(/[[:space:]]*=.*/, "", key); sub(/^[[:space:]]*/, "", key)
            if(key in values) {
                value=substr($0,index($0,"=")+1); gsub(/^[[:space:]]+|[[:space:]]+$/, "", value)
                if(value!=values[key]) {print "Existing custom value for " key > "/dev/stderr"; exit 1}
                next
            }
        }
        { print }
        END {
            if(mode=="enable" && (!cfg || !seen)) {
                if(cfg) print "\n[properties]"
                emit()
            }
        }
        function emit(    key) {
            for(key in values) print key (cfg?" = ":"=") values[key]
        }
    ' "$file" > "$tmp/$file"
    chmod --reference="$file" "$tmp/$file"
done
for file in waydroid.cfg waydroid_base.prop; do mv "$tmp/$file" "$file"; done
