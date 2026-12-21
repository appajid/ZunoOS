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
# Bound each extraction to one batch of at most 16 known 4 MiB test members.
# Keep both archives intact. The GUI continues to show the full member list.
extract_batches() {
    local phase=$1 zip=$2 dest=$3 offset
    local -a parts
    mapfile -t parts < <(awk '{print $2}' work/members.sha256)
    for ((offset=0; offset<${#parts[@]}; offset+=16)); do
        work "${phase}_$offset" x "$zip" "-oC:\\$dest" "${parts[@]:offset:16}"
        sync -d "$dest"/*.bin
    done
}
work TEST t 'C:\work\mixed.zip'
extract_batches EXTRACT 'C:\work\mixed.zip' out
mark CHECK
(cd out && sha256sum -c ../work/members.sha256) >"$d/first"
work CREATE a -tzip -mx=1 'C:\work\roundtrip.zip' 'C:\out\*.bin'
work RETEST t 'C:\work\roundtrip.zip'
extract_batches RESTORE 'C:\work\roundtrip.zip' restored
mark COMPARE
(cd restored && sha256sum -c ../work/members.sha256) >"$d/second"
sha256sum work/mixed.zip work/roundtrip.zip >"$d/zips"
stat -c %s work/roundtrip.zip >>"$d/zips"
mark DONE
wait "$gui"
timeout 35 FEX /usr/lib/wine/wineserver64 -w
mark CLOSED
