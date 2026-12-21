#!/bin/sh
set -eu
test "$(id -u)" = 992
wine() { FEX /usr/lib/wine/wine64 "$@"; }
waitwine() { timeout 35 FEX /usr/lib/wine/wineserver64 -w; }
c=$WINEPREFIX/drive_c
case "$1" in
 install)
    test "$(FEX /usr/bin/uname -m)" = x86_64
    wine --version
    test ! -e "$WINEPREFIX"
    mkdir -p "$c/windows/system32" "$c/install" "$c/work"
    cp /usr/lib/x86_64-linux-gnu/wine/x86_64-windows/zlib1.dll "$c/windows/system32/"
    cp media/7z2606-x64.exe "$c/install/"
    cd "$c"
    echo '9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec  install/7z2606-x64.exe' | sha256sum -c -
    echo BOOT_START "$(cut -d' ' -f1 /proc/uptime)"
    wine wineboot.exe --init
    waitwine
    echo BOOT_END "$(cut -d' ' -f1 /proc/uptime)"
    unlink ../dosdevices/z:
    du -sk "$WINEPREFIX"
    sh /run/fex/media/compact.sh
    echo INSTALL_START "$(cut -d' ' -f1 /proc/uptime)"
    wine 'C:\install\7z2606-x64.exe' /S '/D=C:\7-Zip'
    test -s 7-Zip/7zFM.exe
    echo INSTALL_END "$(cut -d' ' -f1 /proc/uptime)"
    printf 'ZunoOS ARM64 FEX Wine 7-Zip 26.06\r\n' >work/zuno.txt
    wine 'C:\7-Zip\7z.exe' a -tzip 'C:\work\zuno.zip' 'C:\work\zuno.txt' >"$XDG_RUNTIME_DIR/create.log" 2>&1
    cat "$XDG_RUNTIME_DIR/create.log"
    waitwine
    unlink install/7z2606-x64.exe
    sha256sum work/zuno.txt work/zuno.zip 7-Zip/7zFM.exe 7-Zip/7z.exe > "$HOME/checksums"
    cat "$HOME/checksums"
    for exe in 7-Zip/7zFM.exe 7-Zip/7z.exe; do
        pos=$(od -An -tu4 -j60 -N4 "$exe")
        test "$(od -An -tx1 -j"$pos" -N6 "$exe" | tr -d ' ')" = 504500006486
        echo "PE_AMD64 $exe"
    done
    du -sk "$HOME" /state/fex-libs
    ;;
 launch)
    cd "$c"
    test ! -e ../dosdevices/z:
    wine 'C:\7-Zip\7zFM.exe' 'C:\work\zuno.zip' >"$XDG_RUNTIME_DIR/gui.log" 2>&1
    waitwine ;;
 verify)
    cd "$c"
    sha256sum -c "$HOME/checksums"
    wine 'C:\7-Zip\7z.exe' t 'C:\work\zuno.zip' >"$XDG_RUNTIME_DIR/test.log" 2>&1
    cat "$XDG_RUNTIME_DIR/test.log"
    wine 'C:\7-Zip\7z.exe' x 'C:\work\zuno.zip' '-oC:\recovered' >"$XDG_RUNTIME_DIR/extract.log" 2>&1
    cat "$XDG_RUNTIME_DIR/extract.log"
    waitwine
    cmp work/zuno.txt recovered/zuno.txt
    sha256sum work/zuno.zip recovered/zuno.txt ;;
 uninstall)
    cd "$c"
    wine 'C:\7-Zip\Uninstall.exe' /S
    waitwine
    test ! -e 7-Zip/7zFM.exe
    test ! -e 7-Zip/7z.exe
    head -2 "$HOME/checksums" | sha256sum -c -
    echo UNINSTALLED_DATA_RETAINED ;;
 *) exit 2 ;;
esac

