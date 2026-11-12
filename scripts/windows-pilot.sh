#!/bin/sh
set -eu
export WINEPREFIX=/var/lib/zuno-windows/prefix WINEARCH=win64
export WAYLAND_DISPLAY=/run/zuno/wayland-0 XDG_RUNTIME_DIR=/run/zuno-windows
export WINEDLLOVERRIDES='mscoree,mshtml,winemenubuilder.exe=d'
unset DISPLAY
wine=/usr/lib/wine/wine64
printf 'M7_PILOT_INIT uid=%s\n' "$(id -u)"
timeout 180 "$wine" wineboot.exe -u
printf "M7_PILOT_PREFIX_READY\n"
mkdir -p "$WINEPREFIX/drive_c/install"
cp /usr/share/zunoos/windows/7z2606-x64.exe "$WINEPREFIX/drive_c/install/"
rm -f "$WINEPREFIX/dosdevices/z:"
mkdir -p "$WINEPREFIX/drive_c/work"
printf 'ZunoOS M7 Windows archive round trip\r\nUTF-8: café\r\n' > "$WINEPREFIX/drive_c/work/sample.txt"
timeout 90 "$wine" 'C:\install\7z2606-x64.exe' /S '/D=C:\7-Zip'
[ -f "$WINEPREFIX/drive_c/7-Zip/7zFM.exe" ]
printf 'M7_PILOT_INSTALLED\n'
"$wine" 'C:\7-Zip\7z.exe' i
"$wine" 'C:\7-Zip\7zFM.exe' 'C:\work\' &
printf 'M7_PILOT_GUI\n'
wait
