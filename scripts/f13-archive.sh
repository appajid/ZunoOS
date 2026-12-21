#!/bin/bash
# Runs in an instrumented child after all ordinary UI boots.
set -euo pipefail
test "$(id -u)" = 992
cd "$WINEPREFIX/drive_c"
test ! -L ../dosdevices/z:
test ! -e verify-f13
test ! -e journey.txt
zip() {
    timeout 60 FEX /usr/lib/wine/wine64 'C:\7-Zip\7z.exe' "$@" >"$XDG_RUNTIME_DIR/7z.log" 2>&1 || { cat "$XDG_RUNTIME_DIR/7z.log"; exit 1; }
    cat "$XDG_RUNTIME_DIR/7z.log"
}
case "$1" in
    keep)
        name=zuno
        file=journey.txt
        test -s work/zuno.zip
        ;;
    delete)
        test ! -e work/zuno.zip
        test "$(ls -A work)" = welcome.txt
        name=post-delete
        file=welcome.txt
        zip a -tzip 'C:\work\post-delete.zip' 'C:\work\welcome.txt'
        ;;
    *) exit 1 ;;
esac
zip t "C:\\work\\$name.zip"
zip x "C:\\work\\$name.zip" '-oC:\verify-f13'
timeout 45 FEX /usr/lib/wine/wineserver64 -w
test -f "verify-f13/$file"
if [ "$1" = delete ]; then
    cmp "verify-f13/$file" work/welcome.txt
    test ! -e work/zuno.zip
fi
sha256sum "verify-f13/$file" "work/$name.zip" 7-Zip/7zFM.exe
echo F13_ARCHIVE_OK
