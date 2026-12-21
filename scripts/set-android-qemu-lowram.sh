#!/bin/sh
# Configure Waydroid while its service is stopped on an installed 1.3.10 test guest.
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
mountpoint -q /state
cd /state/zuno-android
test -s waydroid.cfg && test -s waydroid_base.prop
umask 077
tmp=$(mktemp -d .lowram.XXXXXX)
trap 'rm -f "$tmp/cfg" "$tmp/base"; rmdir "$tmp"' EXIT
awk -v mode="$mode" '
    /^[[:space:]]*\[/ {
        section=($0 ~ /^[[:space:]]*\[properties\][[:space:]]*$/)
        if (section) {
            seen=1
            print
            if (mode=="enable") print "ro.config.low_ram = true"
            next
        }
    }
    section && /^[[:space:]]*ro\.config\.low_ram[[:space:]]*=/ {next}
    {print}
    END {if (!seen && mode=="enable") print "\n[properties]\nro.config.low_ram = true"}
' waydroid.cfg > "$tmp/cfg"
awk -v mode="$mode" '!/^ro\.config\.low_ram=/ {print} END {if (mode=="enable") print "ro.config.low_ram=true"}' waydroid_base.prop > "$tmp/base"
chmod --reference=waydroid.cfg "$tmp/cfg"
chmod --reference=waydroid_base.prop "$tmp/base"
mv "$tmp/cfg" waydroid.cfg
mv "$tmp/base" waydroid_base.prop
