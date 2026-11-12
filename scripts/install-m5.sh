#!/bin/sh
# Invoked only by the Linux image builder with a fresh private root tree.
set -eu
repo=$1; root=$2; arch=$3
rm "$root/usr/bin/zuno-settings"
chroot "$root" useradd --system --uid 993 --user-group --no-create-home --shell /usr/sbin/nologin zuno-app
mkdir -p "$root/usr/share/zuno/sample-bundle" "$root/var/lib/zuno-documents" "$root/etc/systemd/system/zuno-session.service.d"
install -m 755 "$repo/build/m5-$arch/zuno-settings" "$root/usr/share/zuno/sample-bundle/zuno-settings"
install -m 755 "$repo/build/m5-$arch/zuno-settings" "$root/usr/lib/zunoos/zuno-picker"
install -m 755 "$repo/build/m5-$arch/zuno-app-runtime" "$root/usr/bin/zuno-app-runtime"
sha=$(sha256sum "$root/usr/share/zuno/sample-bundle/zuno-settings");sha=${sha%% *}
printf 'schema=1\nid=org.zunoos.Settings\nversion=1\narchitecture=%s\nexecutable=zuno-settings\npermission=file.open.readonly\nsha256=%s\n' "$arch" "$sha" > "$root/usr/share/zuno/sample-bundle/manifest"
cp "$repo/config/apps/"*.service "$root/etc/systemd/system/"
cp "$repo/scripts/wayland-access.sh" "$root/usr/lib/zunoos/wayland-access"
chmod 755 "$root/usr/lib/zunoos/wayland-access"
printf '[Service]\nGroup=zuno-app\nSupplementaryGroups=video\nRuntimeDirectoryMode=0750\nExecStartPost=+/usr/lib/zunoos/wayland-access\n' > "$root/etc/systemd/system/zuno-session.service.d/app.conf"
# M5 lifecycle is managed independently of the compositor; no autolaunch child.
sed -i '/\[autolaunch\]/,$d' "$root/etc/xdg/weston/weston.ini"
sed -i '/<policy user="zuno">/a\  <policy user="zuno-app"><allow send_destination="org.zunoos.Platform1"/></policy>' "$root/etc/dbus-1/system.d/org.zunoos.Platform1.conf"
ln -s ../zuno-portal.service "$root/etc/systemd/system/multi-user.target.wants/zuno-portal.service"
printf 'Welcome to ZunoOS. This document was opened with your permission.\n' > "$root/var/lib/zuno-documents/welcome.txt"
printf 'This private document must not be accessible to the sample app.\n' > "$root/var/lib/zuno-documents/private.txt"
ln -s private.txt "$root/var/lib/zuno-documents/link.txt"
chmod 700 "$root/var/lib/zuno-documents"
chmod 600 "$root/var/lib/zuno-documents/"*.txt 2>/dev/null || true
cp "$repo/scripts/application-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
chmod 755 "$root/usr/lib/zunoos/boot-evidence"
# Ordinary preview installs and launches the sample too, through the contract.
cp "$repo/config/apps/zuno-first-app.service" "$root/etc/systemd/system/"
ln -s ../zuno-first-app.service "$root/etc/systemd/system/multi-user.target.wants/zuno-first-app.service"
sed -i 's/native IPC preview/application contract preview/' "$root/etc/os-release" "$root/etc/issue" "$root/etc/issue.net"
