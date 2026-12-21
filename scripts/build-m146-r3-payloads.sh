#!/bin/sh
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 64
arch=$1;case "$arch" in amd64|arm64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out="$repo/build/m146-r3-$arch";keys="$repo/build/m9-keys"
[ -x "$out/zuno-update" ];mkdir -p "$out/bundles"
# Use the retained M9 trust identity for a real migration. Never generate keys here.
for key in trusted untrusted;do [ -f "$keys/$key.key.pem" ] && [ -f "$keys/$key.cert.pem" ];done
L=$(losetup --find --show --partscan "$repo/build/m146-r3-stage-$arch/stage.img");part=$L
[ "$arch" != amd64 ] || part=${L}p1
root=$(mktemp -d)
cleanup(){ for path in "$root/dev" "$root/proc" "$root/sys" "$root";do mountpoint -q "$path" && umount "$path" || :;done;losetup -d "$L" || :;rmdir "$root" || :;};trap cleanup EXIT
mount "$part" "$root"
mount --bind /dev "$root/dev";mount -t proc proc "$root/proc";mount --bind /sys "$root/sys"
: # M12 crypto module closure prepared and recorded separately
umount "$root/dev" "$root/proc" "$root/sys"
[ "$(findmnt -Rnr "$root" | wc -l)" = 1 ] || { echo UNEXPECTED_NESTED_MOUNTS;exit 1; }
sed -i '/^mountprefix=/d;/^\[system\]$/a mountprefix=/run/rauc' "$root/etc/rauc/system.conf"
# Keep the verified on-demand service policy in clean builds too.
rm -f "$root/etc/systemd/system/multi-user.target.wants/rauc.service"
install -m755 "$out/zuno-update" "$root/usr/lib/zunoos/zuno-update"
install -m644 "$keys/trusted.cert.pem" "$root/etc/rauc/keyring.pem"
install -m644 "$repo/config/updates/zuno-update-health.service" "$root/etc/systemd/system/"
install -m755 "$repo/tests/m146/agent-r3.sh" "$root/usr/lib/zunoos/m9-test-agent"
install -m644 "$repo/tests/m12/zuno-test.service" "$root/etc/systemd/system/zuno-m9-test.service"
rm -f "$root/etc/systemd/system/multi-user.target.wants/m110-test-agent.service"
ln -sf /dev/null "$root/etc/systemd/system/m110-test-agent.service"
# Remove live-only artifacts from the installed system payload.
rm -f "$root/usr/lib/zunoos/zuno-install" "$root/usr/lib/zunoos/m12-install-fixture" "$root/etc/zunoos/install-source.pin" "$root/etc/zunoos-m12-profile" "$root/etc/zunoos-m12-arch"
ln -sf ../zuno-m9-test.service "$root/etc/systemd/system/multi-user.target.wants/zuno-m9-test.service"
ln -sf ../zuno-update-health.service "$root/etc/systemd/system/multi-user.target.wants/zuno-update-health.service"
for unit in grub-common.service grub-initrd-fallback.service;do ln -sf /dev/null "$root/etc/systemd/system/$unit";done
mkdir -p "$root/etc/systemd/journald.conf.d"
printf '[Journal]\nStorage=volatile\nRuntimeMaxUse=4M\nRuntimeMaxFileSize=1M\nRuntimeMaxFiles=4\n' > "$root/etc/systemd/journald.conf.d/m9.conf"
cp "$root/usr/lib/zunoos/zuno-shell" "$out/original-zuno-shell"
printf '{}\n' > "$out/payload-image-hashes.json"
cp "$root/usr/lib/zunoos/settings/manifest" "$out/original-builtin-manifest"
for version in v1 v2 badboot;do
 # Break test-only links before fault injection; a shell failure must not corrupt Settings.
 for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings usr/lib/zunoos/settings/zuno-settings;do rm -f "$root/$f";install -m755 "$out/original-zuno-shell" "$root/$f";done
 cp "$out/original-builtin-manifest" "$root/usr/lib/zunoos/settings/manifest"
 printf '%s\n' "$version" > "$root/usr/lib/zunoos/system-version"
 if [ "$version" = badboot ];then printf '#!/bin/sh\nexit 1\n' > "$root/usr/lib/zunoos/zuno-shell";chmod 755 "$root/usr/lib/zunoos/zuno-shell";fi
 if [ "$version" = badapp ];then sed -i "s/^sha256=.*/sha256=0000000000000000000000000000000000000000000000000000000000000000/" "$root/usr/lib/zunoos/settings/manifest";fi
 # Root metadata and package ownership are preserved. No -all-root conversion.
 mksquashfs "$root" "$out/root-$version.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress
 if [ "$version" = v1 ];then grub-fstest "$out/root-v1.squashfs" ls '(loop0)/boot/' > "$out/grub-squashfs-probe.txt";grub-fstest "$out/root-v1.squashfs" cmp '(loop0)/boot/zuno-vmlinuz' "$root/boot/zuno-vmlinuz";grep -q zuno-vmlinuz "$out/grub-squashfs-probe.txt";fi
 if [ "$version" != v1 ];then
  bundle=$(mktemp -d);cp "$out/root-$version.squashfs" "$bundle/rootfs.squashfs"
  printf '[update]\ncompatible=zunoos-m9-%s\nversion=%s\n[bundle]\nformat=verity\n[image.rootfs]\nfilename=rootfs.squashfs\n' "$arch" "$version" > "$bundle/manifest.raucm"
  rauc bundle --cert="$keys/trusted.cert.pem" --key="$keys/trusted.key.pem" "$bundle" "$out/bundles/$version.raucb"

  rauc --keyring="$keys/trusted.cert.pem" info "$out/bundles/$version.raucb" > "$out/verified-$version-info.txt"
  rm -rf "$bundle"
 fi
 python3 "$repo/scripts/record_m9_payload.py" "$out" "$version"
done
rauc --keyring="$keys/trusted.cert.pem" info "$out/bundles/v2.raucb" > "$out/verified-v2-info.txt"
rauc --keyring="$keys/trusted.cert.pem" info "$out/bundles/badboot.raucb" > "$out/verified-badboot-info.txt"
# Restore stage clone to a healthy v1 for reproducible bootloader installation.
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings usr/lib/zunoos/settings/zuno-settings;do install -m755 "$out/original-zuno-shell" "$root/$f";done
cp "$out/original-builtin-manifest" "$root/usr/lib/zunoos/settings/manifest"
printf 'v1\n' > "$root/usr/lib/zunoos/system-version"
sha256sum "$out/root-v1.squashfs" "$out/bundles/"*.raucb "$out/payload-image-hashes.json" > "$out/payload-SHA256SUMS"
cleanup;trap - EXIT
printf 'M9_PAYLOADS_BUILT arch=%s\n' "$arch"
