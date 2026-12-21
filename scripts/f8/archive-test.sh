#!/bin/bash
# QA only. Requests run as UID 992, with the installed Windows CLI and Wine prefix.
set -euo pipefail
test "$(id -u)" = 992
cd "$WINEPREFIX/drive_c"
test ! -L ../dosdevices/z:
zip() { timeout 45 FEX /usr/lib/wine/wine64 'C:\7-Zip\7z.exe' "$@" > "$XDG_RUNTIME_DIR/last.log" 2>&1 || { cat "$XDG_RUNTIME_DIR/last.log"; exit 1; }; cat "$XDG_RUNTIME_DIR/last.log"; }
case "$1" in
  baseline|updated|restored)
    test ! -e journey.txt
    test ! -e "verify-$1"
    zip t 'C:\work\zuno.zip'
    zip x 'C:\work\zuno.zip' "-oC:\\verify-$1"
    sha256sum "verify-$1/journey.txt"
    ;;
  *) exit 64 ;;
esac
timeout 40 FEX /usr/lib/wine/wineserver64 -w
sha256sum work/zuno.zip 7-Zip/7zFM.exe
echo F8_ARCHIVE_OK
