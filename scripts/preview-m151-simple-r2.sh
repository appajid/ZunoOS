#!/bin/bash
set -euo pipefail
sdk=/var/tmp/zuno-compiler.m4-arm64
src=src-m151-ui-preview-r2;out=out-m151-ui-preview-r2
[ ! -e "$sdk/$src" ];mkdir "$sdk/$src" "$sdk/$out"
cp -a hardware-native "$sdk/$src/"
cp tests/m151/preview.cpp tools/prepare-wallpaper.cpp "$sdk/$src/"
cp assets/wallpapers/ZunoOS_Wallpaper_1_4K.png "$sdk/$src/source.png"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror /$src/prepare-wallpaper.cpp -o /$out/prepare-wallpaper \$(pkg-config --cflags --libs cairo)"
chroot "$sdk" /$out/prepare-wallpaper /$src/source.png /$out/wallpaper.png
mkdir -p "$sdk/usr/share/zunoos/branding"
install -m444 "$sdk/$out/wallpaper.png" "$sdk/usr/share/zunoos/branding/wallpaper.png"
unsquashfs -cat build/m1410-r2-arm64/root-v1.squashfs usr/share/zunoos/branding/symbol.png > "$sdk/usr/share/zunoos/branding/symbol.png"
chroot "$sdk" sh /$src/hardware-native/build.sh /$src/hardware-native /$out/product
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/preview.cpp /$src/hardware-native/desktop.cpp /$src/hardware-native/notifications.cpp -o /$out/preview \$(pkg-config --cflags --libs cairo dbus-1)"
chroot "$sdk" env TZ=Asia/Kolkata /$out/preview /$out
cmp "$sdk/$out/wallpaper.png" assets/wallpapers/zuno-waves-1280.png
mkdir -p evidence/m15.1-ui-preview-r2
cp "$sdk/$out/"*.png evidence/m15.1-ui-preview-r2/
python3 - <<'PY'
from pathlib import Path
import json,hashlib,struct
rows={}
for p in Path('assets/wallpapers').glob('*.png'):
 b=p.read_bytes();rows[str(p)]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'dimensions':struct.unpack('>II',b[16:24])}
assert rows['assets/wallpapers/zuno-waves-1280.png']['bytes']<=1024**2
Path('evidence/m15.1-ui-preview-r2/asset-preparation.json').write_text(json.dumps({'scope':'native offscreen preview only, not QEMU verification','assets':rows,'runtime_decoded_bytes':1280*720*4},indent=2)+'\n')
PY
echo M151_SIMPLE_NATIVE_PREVIEW_READY
