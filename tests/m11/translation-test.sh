#!/bin/sh
set -eu
export HOME=/var/lib/zuno-translation WINEPREFIX=/var/lib/zuno-translation/prefix WINEARCH=win64
export XDG_RUNTIME_DIR=/var/lib/zuno-translation/runtime WINEDEBUG=-all WINEDLLOVERRIDES=mscoree,mshtml,winemenubuilder.exe=d
unset DISPLAY WAYLAND_DISPLAY
mkdir -p "$XDG_RUNTIME_DIR";chmod 700 "$XDG_RUNTIME_DIR"
wine=/usr/lib/wine/wine64
cleanup(){ /usr/bin/timeout -k 5 10 /usr/lib/wine/wineserver64 -k || :; }
trap cleanup EXIT
echo M11_TRANSLATION_BEGIN
/usr/bin/timeout -k 5 180 "$wine" wineboot.exe --init
cleanup
/usr/bin/timeout -k 5 15 /usr/lib/wine/wineserver64 -w
rm -f "$WINEPREFIX/dosdevices/z:"
mkdir -p "$WINEPREFIX/drive_c/install" "$WINEPREFIX/drive_c/work"
cp /usr/share/zunoos/windows/7z2606-x64.exe "$WINEPREFIX/drive_c/install/"
printf 'ZunoOS M11 translated CLI test\r\nUTF-8: café\r\n' > "$WINEPREFIX/drive_c/work/source.txt"
/usr/bin/timeout -k 5 180 "$wine" 'C:\install\7z2606-x64.exe' /S '/D=C:\7-Zip'
/usr/bin/timeout -k 5 180 "$wine" 'C:\7-Zip\7z.exe' a 'C:\work\test.7z' 'C:\work\source.txt'
/usr/bin/timeout -k 5 180 "$wine" 'C:\7-Zip\7z.exe' x 'C:\work\test.7z' '-oC:\work\extracted'
cmp "$WINEPREFIX/drive_c/work/source.txt" "$WINEPREFIX/drive_c/work/extracted/source.txt"
sha256sum "$WINEPREFIX/drive_c/work/source.txt" "$WINEPREFIX/drive_c/work/extracted/source.txt"
echo M11_TRANSLATED_CLI_DIGEST_MATCH
cleanup
/usr/bin/timeout -k 5 15 /usr/lib/wine/wineserver64 -w
