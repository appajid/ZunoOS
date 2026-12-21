#!/bin/sh
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
root=$(mktemp -d);L=$(losetup --find --show "$repo/build/wifi-recovery-test-arm64/rootfs.ext4")
cleanup(){ for p in "$root/dev" "$root/proc" "$root";do mountpoint -q "$p" && umount "$p" || :;done;losetup -d "$L";rmdir "$root";};trap cleanup EXIT
mount "$L" "$root";mount --bind /dev "$root/dev";mount -t proc proc "$root/proc"
rm -f "$root/etc/resolv.conf";cp /etc/resolv.conf "$root/etc/resolv.conf"
chroot "$root" apt-get update
chroot "$root" apt-get install -y --no-install-recommends hostapd dnsmasq-base
chroot "$root" apt-get clean
find "$root/var/lib/apt/lists" -mindepth 1 -delete
rm -f "$root/etc/systemd/system/multi-user.target.wants/hostapd.service"
ln -sf /dev/null "$root/etc/systemd/system/hostapd.service"
rm -f "$root/etc/resolv.conf";ln -s /run/systemd/resolve/stub-resolv.conf "$root/etc/resolv.conf"
for b in zuno-wifi-recovery zuno-controls;do install -m755 "$repo/build/m8-arm64/$b" "$root/usr/lib/zunoos/$b";done
cp "$repo/config/hardware/zuno-wifi-sleep.service" "$repo/config/hardware/zuno-resume.service" "$root/etc/systemd/system/"
mkdir -p "$root/etc/systemd/system/sleep.target.wants"
ln -sf ../zuno-wifi-sleep.service "$root/etc/systemd/system/sleep.target.wants/zuno-wifi-sleep.service"
for name in menu collect save;do install -m755 "$repo/scripts/hardware-$name.sh" "$root/usr/lib/zunoos/hardware-$name";done
install -m644 "$repo/assets/hardware/network-test.bin" "$root/usr/share/zunoos/hardware/network-test.bin"
install -m755 "$repo/build/m8-arm64/test-wire" "$root/usr/lib/zunoos/test-wire"
install -m755 "$repo/tests/wifi-recovery/scenarios.sh" "$root/usr/lib/zunoos/test-wifi-recovery"
cat > "$root/etc/systemd/system/zuno-recovery-test.service" <<'UNIT'
[Unit]
Description=Test-only virtual Wi-Fi recovery scenarios
After=systemd-networkd.service zuno-controls.socket systemd-user-sessions.service
[Service]
Type=oneshot
ExecStart=/usr/lib/zunoos/test-wifi-recovery
StandardOutput=journal+console
StandardError=journal+console
TimeoutStartSec=600
[Install]
WantedBy=multi-user.target
UNIT
ln -s ../zuno-recovery-test.service "$root/etc/systemd/system/multi-user.target.wants/zuno-recovery-test.service"
cat > "$root/etc/systemd/system/zuno-sleep-fixture.target" <<'UNIT'
[Unit]
Description=TEST ONLY dependency lifecycle; does not enter kernel suspend
Requires=zuno-wifi-sleep.service
After=zuno-wifi-sleep.service
UNIT
cleanup;trap - EXIT
printf 'TEST_ONLY_HWSIM_FIXTURE_BUILT\n'
