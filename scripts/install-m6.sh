#!/bin/sh
set -eu
repo=$1; root=$2; arch=$3
for path in usr/share/zuno/sample-bundle/zuno-settings usr/lib/zunoos/zuno-picker usr/lib/zunoos/zuno-shell; do
 install -m 755 "$repo/build/m6-$arch/zuno-settings" "$root/$path"
done
install -m 755 "$repo/build/m6-$arch/shell-probe" "$root/usr/lib/zunoos/shell-probe"
install -m 755 "$repo/build/m6-$arch/zuno-app-runtime" "$root/usr/bin/zuno-app-runtime"
sha=$(sha256sum "$root/usr/share/zuno/sample-bundle/zuno-settings");sha=${sha%% *}
sed -i "s/^sha256=.*/sha256=$sha/" "$root/usr/share/zuno/sample-bundle/manifest"
cp "$repo/config/desktop/weston.ini" "$root/etc/xdg/weston/weston.ini"
sed -i '\@ExecStart=/usr/bin/zuno-app-runtime launch@d' "$root/etc/systemd/system/zuno-first-app.service"
cp "$repo/scripts/desktop-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
chmod 755 "$root/usr/lib/zunoos/boot-evidence"
sed -i 's/application contract preview/desktop shell preview/' "$root/etc/os-release" "$root/etc/issue" "$root/etc/issue.net"
