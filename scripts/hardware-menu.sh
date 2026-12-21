#!/bin/sh
# Fixed-action local test menu, not an unrestricted passwordless root shell.
set -u
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] && [ "$(cat /etc/zunoos-m8-diagnostic 2>/dev/null)" = experimental-test-media-only ] || { echo 'Requires the experimental ZunoOS M8 image' >&2;exit 64; }
[ -t 0 ] || { echo 'Diagnostic menu requires a local terminal' >&2;exit 64; }
export LC_ALL=C
umask 077
trap 'stty echo 2>/dev/null || true' EXIT HUP INT TERM
mkdir -p /var/log/zuno-hardware
log=/var/log/zuno-hardware/menu-$(cat /proc/sys/kernel/random/boot_id).log
note(){ printf '%s %s\n' "$(date -u +%FT%TZ)" "$*" | tee -a "$log"; }
pause(){ printf '\nPress Enter to return to the menu: ';read -r ignored; }
save(){ /usr/lib/zunoos/hardware-save "$log"; }

while :;do
 printf '\nZunoOS M8 EXPERIMENTAL HARDWARE DIAGNOSTICS\n'
 printf 'Ctrl+Alt+F1: desktop   Ctrl+Alt+F2: this fixed menu\n'
 printf 'No physical hardware pass is inferred from boot or device enumeration.\n'
 printf '1 Inventory and save logs   2 Wi-Fi setup (temporary credentials)\n'
 printf '3 Verify a known network fixture   4 Audio test\n'
 printf '5 Supervised suspend/resume   6 Save logs and power off\n7 F10 key diagnostic (25 seconds; returns here automatically)\nChoice: '
 read -r choice || exit 0
 case "$choice" in
  1) /usr/lib/zunoos/hardware-collect manual;save;pause ;;
  2)
   iface=
   for p in /sys/class/net/*/wireless;do [ -d "$p" ] || continue;iface=${p%/wireless};iface=${iface##*/};break;done
   if [ -z "$iface" ];then note 'WIFI_INTERFACE_MISSING';pause;continue;fi
   if /usr/lib/zunoos/zuno-wifi-recovery preflight >/dev/null 2>&1;then
    printf 'Wi-Fi is already connected. Choice 3 verifies transfers; choice 5 tests sleep.\n'
    printf 'To replace the working connection, type CHANGE. Otherwise press Enter: ';read -r replace
    if [ "$replace" != CHANGE ];then note WIFI_SETUP_CANCELLED_CONNECTED;pause;continue;fi
   fi
   printf 'SSID (required): ';read -r ssid
   printf 'Wi-Fi password (hidden): ';stty -echo;read -r wifi_secret;stty echo;printf '\n'
   mkdir -p /run/zuno-controls
   printf 'Checking connection; a failed replacement will restore the previous profile.\n'
   if printf '%s\n%s\n' "$ssid" "$wifi_secret" | /usr/lib/zunoos/zuno-wifi-recovery connect "$iface";then
    note WIFI_SETUP_CONNECTED_OR_SUPERSEDED
   else note WIFI_SETUP_FAILED_OR_ROLLED_BACK;fi
   unset wifi_secret
   /usr/lib/zunoos/hardware-collect manual
   pause ;;
  3)
   printf 'Network interface (wlp3s0 for Wi-Fi, enp12s0 for Ethernet): ';read -r transfer_iface
   case "$transfer_iface" in ''|*[!a-zA-Z0-9_.:-]*) note NETWORK_INTERFACE_REJECTED;pause;continue;; esac
   [ -d "/sys/class/net/$transfer_iface" ] || { note NETWORK_INTERFACE_MISSING;pause;continue; }
   note "NETWORK_INTERFACE=$transfer_iface"
   if timeout 20 resolvectl -i "$transfer_iface" query debian.org >> "$log" 2>&1;then note DNS_QUERY_COMPLETED;else note DNS_QUERY_FAILED;fi
   printf 'URL of the Mac network-test.bin fixture (http/https): ';read -r url
   case "$url" in http://*|https://*) ;; *) note NETWORK_URL_REJECTED;pause;continue;; esac
   expected=$(cut -d ' ' -f1 /usr/share/zunoos/hardware/network-test.sha256)
   if curl --interface "$transfer_iface" --proto =http,https --proto-redir =http,https --fail --location --max-time 20 --max-filesize 1048576 "$url" -o /run/zuno-network-test.bin 2>> "$log";then
    actual=$(sha256sum /run/zuno-network-test.bin | cut -d ' ' -f1)
    if [ "$actual" = "$expected" ];then note "NETWORK_TRANSFER_DIGEST_MATCH sha256=$actual";else note "NETWORK_TRANSFER_DIGEST_MISMATCH sha256=$actual";fi
   else transfer_status=$?;note "NETWORK_TRANSFER_FAILED curl_exit=$transfer_status";/usr/lib/zunoos/hardware-collect manual;fi
   save;pause ;;
  4)
   aplay -l
   printf 'ALSA card number (0-7): ';read -r card
   printf 'ALSA device number (0-7): ';read -r device
   case "$card:$device" in [0-7]:[0-7]) ;; *) note AUDIO_SELECTION_REJECTED;pause;continue;; esac
   printf 'Test level: 1 = low (-30 dB), 2 = moderate (-20 dB). Default 1: ';read -r level_choice
   case "$level_choice" in ''|1) level=-30;;2) level=-20;;*) note AUDIO_LEVEL_REJECTED;pause;continue;;esac
   audio_log=$(mktemp /var/log/zuno-hardware/audio-XXXXXX.log)
   if /usr/lib/zunoos/hardware-audio-test "$card" "$device" "$level" > "$audio_log" 2>&1;then
    note "AUDIO_COMMAND_COMPLETED target_db=$level; audibility still needs observation"
   else note "AUDIO_COMMAND_FAILED target_db=$level";fi
   cat "$audio_log"
   /usr/lib/zunoos/hardware-save "$audio_log" || note AUDIO_LOG_SAVE_FAILED
   printf 'Did you hear both channels? Type yes or no: ';read -r observation
   case "$observation" in yes|no) note "AUDIO_USER_OBSERVATION=$observation card=$card device=$device";; *) note AUDIO_OBSERVATION_UNRECORDED;;esac
   save;pause ;;
  5)
   printf 'Physical target only. Be present with access to its power button.\n'
   printf 'A 30-second RTC wake must arm successfully. Type SUSPEND to proceed: ';read -r confirmation
   if [ "$confirmation" != SUSPEND ];then note SUSPEND_CANCELLED;continue;fi
   if ! /usr/lib/zunoos/zuno-wifi-recovery preflight;then note SUSPEND_SKIPPED_WIFI_BASELINE_MISSING;save;pause;continue;fi
   previous_resume=$(cat /run/zuno-controls/resume-complete 2>/dev/null || true)
   if ! rtcwake -m no -s30;then note SUSPEND_SKIPPED_RTC_WAKE_UNAVAILABLE;pause;continue;fi
   note SUSPEND_REQUESTED;save;sync
   if systemctl suspend;then note 'SUSPEND_COMMAND_RETURNED; inspect kernel logs to prove real entry/resume';else note SUSPEND_COMMAND_FAILED;fi
   printf 'Waiting for post-wake recovery and evidence; do not repeat suspend yet.\n'
   n=0;ready=no
   while [ "$n" -lt 150 ];do
    current_resume=$(cat /run/zuno-controls/resume-complete 2>/dev/null || true)
    if [ -n "$current_resume" ] && [ "$current_resume" != "$previous_resume" ];then ready=yes;break;fi
    sleep 1;n=$((n+1))
   done
   if [ "$ready" = yes ];then note RESUME_EVIDENCE_READY;else note RESUME_EVIDENCE_TIMEOUT;fi
   save;pause ;;
  7)
   note KEYTRACE_REQUESTED;save
   printf 'Open Settings first. During the next 25 seconds: press F10, wait, press Fn+F10.\n'
   printf 'Only function keys and modifier states are recorded; text keys are excluded.\n'
   printf 'Press Enter to start: ';read -r ignored
   trace=$(mktemp /var/log/zuno-hardware/keytrace-XXXXXX.log)
   printf 'KEYTRACE_BOOT_ID=%s\n' "$(cat /proc/sys/kernel/random/boot_id)" > "$trace"
   note "KEYTRACE_STARTED file=${trace##*/}";save
   /usr/lib/zunoos/hardware-save "$trace" || note KEYTRACE_INITIAL_SAVE_FAILED
   /usr/lib/zunoos/zuno-keytrace >> "$trace" 2>&1 & trace_pid=$!
   sleep 1;chvt 1
   wait "$trace_pid";trace_status=$?
   chvt 2
   note "KEYTRACE_FINISHED status=$trace_status"
   if /usr/lib/zunoos/hardware-save "$trace";then note "KEYTRACE_SAVED file=${trace##*/}";else note KEYTRACE_SAVE_FAILED;fi
   /usr/lib/zunoos/hardware-collect manual;save;pause ;;
  6) for retained in /var/log/zuno-hardware/keytrace-*.log /var/log/zuno-hardware/audio-*.log;do
    [ -f "$retained" ] || continue
    /usr/lib/zunoos/hardware-save "$retained" || note RETAINED_DIAGNOSTIC_SAVE_FAILED
   done
   note POWEROFF_REQUESTED;/usr/lib/zunoos/hardware-collect manual;save;sync;systemctl poweroff;exit 0 ;;
  *) printf 'Select 1 through 7.\n' ;;
 esac
done
