#!/bin/bash
# Run the CLI and the graphical file manager in one restricted FEX service.
set -Eeuo pipefail
test "$(id -u)" = 992
cd "$WINEPREFIX/drive_c"
test ! -e ../dosdevices/z:
sha256sum -c "$HOME/checksums"
d=$XDG_RUNTIME_DIR
wine() { FEX /usr/lib/wine/wine64 "$@"; }
mark() { echo "$1 $(cut -d' ' -f1 /proc/uptime)" >> "$d/phases"; }
trap 'mark ERROR' ERR
wine 'C:\7-Zip\7zFM.exe' 'C:\work\mixed.zip' >"$d/gui.log" 2>&1 &
gui=$!
for i in {1..180}; do test ! -e "$d/go" || break; sleep 1; done
test -e "$d/go"
work() {
    local phase=$1
    mark "$phase"
    shift
    wine 'C:\7-Zip\7z.exe' "$@" -bd -bso1 -mmt=1 >"$d/$phase.log" 2>&1
    echo "$phase OK" >>"$d/codes"
    grep -q 'Everything is Ok' "$d/$phase.log"
}
extract_one() {
    local phase=$1 zip=$2 dest=$3
    if test ! -f /run/fex/auto; then
        work "$phase" x "$zip" "-oC:\\$dest"
        return
    fi
    mkdir "$dest" "$dest/staging"
    work "$phase" x "$zip" "-oC:\\$dest\\staging" single.bin
    bash /run/fex/sink.sh "$dest/staging/single.bin" "$dest/single.bin" \
        "$(cut -c1-64 work/members.sha256)" 268435456
    rmdir "$dest/staging"
    echo "PUBLISHED $dest" >>"$d/codes"
}
work TEST t 'C:\work\mixed.zip'
extract_one EXTRACT 'C:\work\mixed.zip' out
mark CHECK
(cd out && sha256sum -c ../work/members.sha256) >"$d/first"
work CREATE a -tzip -mx=1 'C:\work\roundtrip.zip' 'C:\out\*.bin'
work RETEST t 'C:\work\roundtrip.zip'
extract_one RESTORE 'C:\work\roundtrip.zip' restored
mark COMPARE
(cd restored && sha256sum -c ../work/members.sha256) >"$d/second"
sha256sum work/mixed.zip work/roundtrip.zip >"$d/zips"
stat -c %s work/roundtrip.zip >>"$d/zips"
mark DONE
wait "$gui"
timeout 35 FEX /usr/lib/wine/wineserver64 -w
mark CLOSED
