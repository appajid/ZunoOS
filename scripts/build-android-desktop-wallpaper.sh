#!/bin/bash
# Add a resource-only overlay to the optional Android media. All inputs are read-only.
set -euo pipefail
src=/mnt/previous/amd64/cold-r5
out=/alpha/amd64/cold-r7
mkdir -p "$out"
test ! -e "$out/root.squashfs"
(cd "$src" && sha256sum -c artifacts.sha256)
w=$(mktemp -d)
mount -t tmpfs -o size=32M tmpfs "$w"
trap 'umount -R "$w"; rmdir "$w"' EXIT
mkdir "$w"/{pack,root,sys,checked,upper,work,merged}
mount -o ro,loop "$src/root.squashfs" "$w/root"
mount -o ro,loop "$src/android.squashfs" "$w/pack"
image=usr/share/waydroid-extra/images/system.img
# The edited image lives on the export drive, outside the RAM-backed mount staging area.
img="$out/system.work"
cp --sparse=always "$w/pack/$image" "$img"
mount -o rw,loop,nodev,nosuid,noexec "$img" "$w/sys"
dir="$w/sys/system/product/overlay"
test -d "$dir"
app=ZunoDesktopWallpaper.apk
mkdir -p "$dir"
test ! -e "$dir/$app"
install -m644 /alpha/"$app" "$dir/$app"
# Preserve the image's normal SELinux label for an immutable system resource.
python3 - "$dir" "$w/sys/system/framework/framework-res.apk" "$app" <<'LABEL'
import os,sys
from pathlib import Path
directory, reference, name = sys.argv[1:]
if 'security.selinux' in os.listxattr(reference):
    label=os.getxattr(reference,'security.selinux')
    for path in (Path(directory),Path(directory)/name):
        if 'security.selinux' not in os.listxattr(path):
            os.setxattr(path,'security.selinux',label)
LABEL
if [ -f "$dir/config/config.xml" ]; then
    python3 - "$dir/config/config.xml" <<'CONFIG'
import sys
from pathlib import Path
import xml.etree.ElementTree as ET
p=Path(sys.argv[1])
text=p.read_text()
assert ET.fromstring(text).tag=='config' and text.count('</config>')==1
entry='<overlay package="org.zunoos.android.desktopwallpaper" enabled="true" mutable="false"/>'
assert text.count('<config>')==1
p.write_text(text.replace('<config>', '<config>\n'+entry))
CONFIG
fi
umount "$w/sys"
e2fsck -fn "$img"
mount -o ro,noload,loop "$img" "$w/sys"
cmp "$dir/$app" /alpha/"$app"
mount --bind "$img" "$w/pack/$image"
mksquashfs "$w/pack" "$out/android.tmp" -comp zstd -Xcompression-level 6 -b 64K -processors 2 -noappend -no-progress >/dev/null
mount -o ro,loop "$out/android.tmp" "$w/checked"
diff -qr --no-dereference "$w/pack" "$w/checked"
umount "$w/checked"
mv "$out/android.tmp" "$out/android.squashfs"
mount -t overlay overlay -o "lowerdir=$w/root,upperdir=$w/upper,workdir=$w/work" "$w/merged"
helper=usr/lib/zunoos/start-android-settings
install -m755 "/mnt/zuno/config/app-profiles/start-android-settings" "$w/merged/$helper"
pin=usr/lib/zunoos/android-pack.pin
printf '%s %s\n' "$(sha256sum "$out/android.squashfs" | cut -d' ' -f1)" "$(stat -c %s "$out/android.squashfs")" >> "$w/merged/$pin"
mksquashfs "$w/merged" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o ro,loop "$out/root.tmp" "$w/checked"
cmp "$w/merged/$pin" "$w/checked/$pin"
cmp "/mnt/zuno/config/app-profiles/start-android-settings" "$w/checked/$helper"
umount "$w/checked"
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum android.squashfs root.squashfs >artifacts.sha256)
umount "$w/pack/$image"
umount "$w/sys"
rm -- "$img"
echo ZUNO_DESKTOP_WALLPAPER_IMAGE_VERIFIED
