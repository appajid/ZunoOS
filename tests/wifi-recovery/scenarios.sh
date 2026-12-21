#!/bin/sh
# TEST ONLY: virtual radios and AP namespace; no physical RF or kernel suspend.
set -eu
base=/run/zuno-recovery-test
mkdir -p "$base" /var/log/zuno-hardware
fail(){ echo "WIFI_TEST_FAIL $*";ip -brief address;systemctl status zuno-wifi.service --no-pager || :;tail -n30 "$base/hostapd.log" 2>/dev/null || :;exit 1; }
mark(){ echo "WIFI_TEST_PASS $*"; }
trap 'code=$?; if [ "$code" != 0 ];then echo WIFI_TEST_ABORT;fi' EXIT
modprobe mac80211_hwsim radios=2
for n in $(seq 1 30);do [ -d /sys/class/net/wlan1/wireless ] && break;sleep 1;done
[ -d /sys/class/net/wlan1/wireless ] || fail no-virtual-station
iw dev wlan0 del
iw phy phy0 interface add ap0 type __ap
ip netns add zuno-test-ap
iw phy phy0 set netns name zuno-test-ap
ip -n zuno-test-ap link set lo up
ip -n zuno-test-ap address add 10.60.0.1/24 dev ap0
ip -n zuno-test-ap link set ap0 up
cat > "$base/hostapd.conf" <<'AP'
interface=ap0
driver=nl80211
ssid=ZunoRecoveryTest
hw_mode=g
channel=1
wpa=2
wpa_key_mgmt=WPA-PSK
rsn_pairwise=CCMP
wpa_passphrase=RecoveryTest1234
AP
ip netns exec zuno-test-ap /usr/sbin/hostapd "$base/hostapd.conf" > "$base/hostapd.log" 2>&1 &
ap_pid=$!
ip netns exec zuno-test-ap /usr/sbin/dnsmasq --conf-file=/dev/null --keep-in-foreground --user=root --bind-interfaces --interface=ap0 --no-hosts --no-resolv --dhcp-range=10.60.0.20,10.60.0.40,255.255.255.0,5m --dhcp-option=3,10.60.0.1 --dhcp-option=6,10.60.0.1 --address=/fixture.zuno.test/10.60.0.1 --dhcp-leasefile="$base/leases" --log-facility=- > "$base/dnsmasq.log" 2>&1 &
ip netns exec zuno-test-ap /usr/lib/zunoos/test-wire serve /usr/share/zunoos/hardware/network-test.bin > "$base/http.log" 2>&1 &
sleep 2
ctl(){ runuser -u zuno -- /usr/lib/zunoos/test-wire ctl "$1"; }
# Hex strings are fixed TEST credentials; never use a person's Wi-Fi profile here.
connect(){ ctl "$(printf 'WIFI\twlan1\t5a756e6f5265636f7665727954657374\t5265636f766572795465737431323334')"; }
wait_link(){ for n in $(seq 1 35);do if ip -4 -o address show dev wlan1 scope global | grep -q 'inet ' && [ "$(cat /sys/class/net/wlan1/carrier 2>/dev/null)" = 1 ];then return;fi;sleep 1;done;fail link-not-ready; }
transfer(){ curl --interface wlan1 --fail --silent --show-error --max-time 8 http://10.60.0.1:8080/network-test.bin -o "$base/payload" || fail transfer;expected=$(cut -d' ' -f1 /usr/share/zunoos/hardware/network-test.sha256);actual=$(sha256sum "$base/payload" | cut -d' ' -f1);[ "$actual" = "$expected" ] || fail digest; }
recovery=/usr/lib/zunoos/zuno-wifi-recovery
if "$recovery" preflight;then fail offline-preflight-was-accepted;fi
"$recovery" prepare
"$recovery" recover
if systemctl is-active --quiet zuno-wifi.service;then fail offline-started-wifi;fi
mark offline-not-connected-or-recovered
connect;wait_link;transfer
resolvectl -i wlan1 query fixture.zuno.test
"$recovery" preflight
mark associated-DHCP-DNS-verified-transfer
if [ "${ZUNO_TEST_MENU_ONLY:-0}" = 1 ];then
 original=$(sha256sum /run/zuno-controls/wifi.conf | cut -d' ' -f1)
 if printf 'ZunoRecoveryTest\nWrongSecret1234\n' | "$recovery" connect wlan1;then fail wrong-password-accepted;fi
 [ "$original" = "$(sha256sum /run/zuno-controls/wifi.conf | cut -d' ' -f1)" ] || fail wrong-password-lost-previous-profile
 wait_link;transfer;mark wrong-password-restores-previous-transfer
 before=$(systemctl show -p MainPID --value zuno-wifi.service)
 printf '2\n\n\n' | timeout 15 script -q -e -c /usr/lib/zunoos/hardware-menu /dev/null > "$base/menu-cancel.log" 2>&1 || fail diagnostic-menu-cancel
 grep -q WIFI_SETUP_CANCELLED_CONNECTED "$base/menu-cancel.log" || fail missing-connected-guard
 [ "$before" = "$(systemctl show -p MainPID --value zuno-wifi.service)" ] || fail menu-cancel-restarted
 transfer;mark menu-connected-setup-cancel-preserves-transfer
 count=$(find /var/log/zuno-hardware -name '*manual*.log' | wc -l)
 printf '3\nwlan1\nhttp://10.60.0.1:9/network-test.bin\n\n' | timeout 40 script -q -e -c /usr/lib/zunoos/hardware-menu /dev/null > "$base/menu-transfer.log" 2>&1 || fail diagnostic-failed-transfer
 grep -q 'NETWORK_TRANSFER_FAILED curl_exit=' /var/log/zuno-hardware/menu-*.log || fail curl-status-not-recorded
 grep -q 'curl:' /var/log/zuno-hardware/menu-*.log || fail curl-error-not-recorded
 [ "$(find /var/log/zuno-hardware -name '*manual*.log' | wc -l)" -gt "$count" ] || fail failed-transfer-not-captured
 transfer;mark menu-failed-transfer-captures-status-and-state
 echo WIFI_MENU_TEST_ALL_PASSED
 sync;systemctl poweroff;exit 0
fi
# Invalid input must not alter a working connection or its generation.
old_intent=$(cat /run/zuno-controls/wifi.intent)
before=$(systemctl show -p MainPID --value zuno-wifi.service)
if printf '\n12345678\n' | "$recovery" connect wlan1;then fail empty-SSID-accepted;fi
[ "$old_intent" = "$(cat /run/zuno-controls/wifi.intent)" ] || fail invalid-input-changed-intent
[ "$before" = "$(systemctl show -p MainPID --value zuno-wifi.service)" ] || fail invalid-input-restarted
transfer;mark empty-SSID-preserves-working-connection
# A non-existent replacement must restore the old private profile and link.
old_config=$(sha256sum /run/zuno-controls/wifi.conf | cut -d' ' -f1)
if printf 'ZunoMissingAP\n12345678\n' | "$recovery" connect wlan1;then fail missing-AP-accepted;fi
[ "$old_config" = "$(sha256sum /run/zuno-controls/wifi.conf | cut -d' ' -f1)" ] || fail rollback-profile-mismatch
[ "$old_intent" = "$(cat /run/zuno-controls/wifi.intent)" ] || fail rollback-generation-mismatch
wait_link;transfer;mark failed-replacement-restores-working-profile-and-transfer
printf 'ZunoRecoveryTest\nRecoveryTest1234\n' | "$recovery" connect wlan1
wait_link;transfer;mark diagnostic-setup-success
# Concurrent deliberate disconnect wins over a pending failed replacement.
printf 'ZunoMissingAP\n12345678\n' | "$recovery" connect wlan1 > "$base/setup-result" 2>&1 &
setup_pid=$!;sleep 3;ctl DISCONNECT;wait "$setup_pid"
grep -q WIFI_SETUP_SUPERSEDED "$base/setup-result" || fail setup-did-not-honor-disconnect
if systemctl is-active --quiet zuno-wifi.service;then fail setup-resurrected-disconnect;fi
connect;wait_link;transfer;mark setup-preserves-concurrent-disconnect
# Healthy connections are preserved without a gratuitous restart.
"$recovery" prepare
before=$(systemctl show -p MainPID --value zuno-wifi.service)
"$recovery" recover
[ "$before" = "$(systemctl show -p MainPID --value zuno-wifi.service)" ] || fail healthy-restarted
mark healthy-no-restart
# Exercise the real dependency lifecycle without claiming a physical sleep.
for cycle_number in 1 2 3 4 5;do
systemctl start zuno-sleep-fixture.target
cycle=$(sed -n '2p' /run/zuno-controls/wifi.sleep)
systemctl stop zuno-wifi.service
ip link set wlan1 down
systemctl stop zuno-sleep-fixture.target
for n in $(seq 1 130);do [ "$(cat /run/zuno-controls/resume-complete 2>/dev/null || true)" = "$cycle" ] && break;sleep 1;done
[ "$(cat /run/zuno-controls/resume-complete 2>/dev/null || true)" = "$cycle" ] || fail resume-lifecycle-timeout
wait_link;transfer
resolvectl -i wlan1 query fixture.zuno.test
mark "simulated-link-loss-recovered-through-post-service cycle=$cycle_number"
done
# Deliberate disconnect must never be undone by a stale sleep snapshot.
"$recovery" prepare
ctl DISCONNECT
"$recovery" recover
if systemctl is-active --quiet zuno-wifi.service;then fail disconnect-resurrected;fi
mark explicit-disconnect-preserved
connect;wait_link;transfer
"$recovery" prepare
connect;wait_link
before=$(systemctl show -p MainPID --value zuno-wifi.service)
"$recovery" recover
[ "$before" = "$(systemctl show -p MainPID --value zuno-wifi.service)" ] || fail new-profile-restarted
mark changed-profile-not-overwritten
"$recovery" prepare
rf=$(find -L /sys/class/net/wlan1/phy80211 -maxdepth 1 -name 'rfkill*' -printf '%f\n' | head -n1)
[ -n "$rf" ] || fail no-rfkill
rfkill block "${rf#rfkill}"
"$recovery" recover | tee "$base/radio-result"
grep -q 'RESULT Blocked' "$base/radio-result" || fail blocked-radio-policy
[ "$(cat /sys/class/net/wlan1/phy80211/$rf/soft)" = 1 ] || fail radio-was-unblocked
mark radio-block-preserved
rfkill unblock "${rf#rfkill}";connect;wait_link;transfer
# A lost AP must terminate after one bounded attempt, not loop forever.
"$recovery" prepare
kill "$ap_pid";wait "$ap_pid" || :
systemctl stop zuno-wifi.service
"$recovery" recover | tee "$base/unavailable-result"
[ "$(grep -c 'REPAIR_ATTEMPT count=1' "$base/unavailable-result")" = 1 ] || fail retry-not-bounded
grep -q 'RESULT Failed' "$base/unavailable-result" || fail unavailable-AP-not-reported
mark unavailable-AP-recovery-returned
journalctl -b --no-pager -o cat -u zuno-resume.service
printf 'WIFI_TEST_ALL_PASSED scope=virtual-radio-emulated-resume-not-physical-S3\n'
sync
systemctl poweroff
