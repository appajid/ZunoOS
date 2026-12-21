#!/bin/sh
# On-demand diagnostic collector. Never suspends, formats or mounts internal disks.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] && [ "$(cat /etc/zunoos-m8-diagnostic 2>/dev/null)" = experimental-test-media-only ] || { echo 'Requires the experimental ZunoOS M8 image' >&2;exit 64; }
case "${1:-}" in boot|manual|resume) kind=$1 ;; *) exit 2 ;; esac
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
if [ "$kind" = boot ];then
 n=0
 until journalctl -b --no-pager -o cat -u zuno-session.service | grep -q 'ZUNO_M8 FRAME';do
  systemctl is-failed --quiet zuno-session.service && break
  n=$((n+1));[ "$n" -lt 120 ] || break;sleep .25
 done
fi
base=/var/log/zuno-hardware
mkdir -p -m700 "$base"
boot=$(cat /proc/sys/kernel/random/boot_id)
file=$(mktemp "$base/$boot-$kind-XXXXXX.log")
{
 printf 'ZUNO_M8_DIAGNOSTIC kind=%s boot=%s\n' "$kind" "$boot"
 printf 'NOT_A_HARDWARE_CERTIFICATION\n'
 uname -a;cat /etc/os-release /proc/cmdline
 printf '\nVIRTUALIZATION\n';systemd-detect-virt || true
 printf '\nCPU\n';grep -E 'model name|Hardware|Revision' /proc/cpuinfo || true
 printf '\nPCI\n';lspci -nnk || true
 printf '\nUSB\n';lsusb || true
 printf '\nINPUT\n';cat /proc/bus/input/devices || true
 printf '\nDRM\n';for p in /sys/class/drm/card*-*/status;do [ -f "$p" ] || continue;echo "$p";cat "$p";cat "${p%status}modes" || true;done
 printf '\nNETWORK\n';ip -brief link;ip -brief address;ip route;rfkill list || true
 printf '\nAUDIO\n';cat /proc/asound/cards 2>/dev/null || true;aplay -l || true
 for card_path in /proc/asound/card[0-7];do
  [ -d "$card_path" ] || continue;card=${card_path##*/card}
  printf '\nALSA_MIXER card=%s\n' "$card";amixer -c "$card" contents || true
  for codec in "$card_path"/codec#*;do [ -f "$codec" ] || continue;cat "$codec";done
 done
 printf '\nSLEEP_CAPABILITIES_NOT_A_RESUME_TEST\n';cat /sys/power/state /sys/power/mem_sleep 2>/dev/null || true
 printf '\nMEMORY\n';cat /proc/meminfo /proc/stat
 printf '\nBOOT_TIME\n';systemd-analyze time || true
 printf '\nFAILED_UNITS\n';systemctl --failed --no-legend --no-pager
 printf '\nKERNEL_LOG\n';dmesg
 printf '\nSESSION_LOG\n';journalctl -b --no-pager -o short-monotonic -u zuno-session.service -u zuno-app.service -u zuno-platform.service -u zuno-portal.service -u zuno-controls.service -u zuno-wifi.service -u zuno-wifi-sleep.service -u zuno-resume.service -u systemd-suspend.service -u systemd-networkd.service
 printf 'M8_DIAGNOSTIC_END\n'
} > "$file" 2>&1
if [ "$kind" = boot ] || [ "$kind" = resume ];then
 if [ "$kind" = boot ];then sleep 60;else sleep 10;fi
 for n in 1 2 3;do
  printf 'M8_IDLE_SAMPLE=%s uptime=%s\n' "$n" "$(cut -d ' ' -f1 /proc/uptime)" >> "$file"
  cat /proc/meminfo /proc/stat >> "$file"
  [ "$n" = 3 ] || sleep 5
 done
 for name in weston zuno-shell zuno-platform zuno-app-runtime;do
  for pid in $(pidof "$name" || true);do
   printf 'M8_PROCESS name=%s pid=%s\n' "$name" "$pid" >> "$file"
   cat "/proc/$pid/status" "/proc/$pid/smaps_rollup" >> "$file" 2>/dev/null || true
  done
 done
fi
/usr/lib/zunoos/hardware-save "$file"
printf 'M8_INVENTORY_SAVED path=%s; review observations before claiming a pass\n' "$file"
