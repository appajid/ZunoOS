#!/bin/bash
# One fixture per job. Clean up only this worker's unpublished output.
set -euo pipefail
test "$(id -u)" = 992
cd "$WINEPREFIX/drive_c"
dest=$1
test "$dest" = small || test "$dest" = out || test "$dest" = retry
test -d "$dest" && test ! -L "$dest" || exit 1
test ! -e "$dest/single.bin" && test ! -L "$dest/single.bin" || exit 17
available=$(df -B1 --output=avail "$dest" | tail -1)
echo SPACE "$dest" "$available"
if (( available < 268435456+4194304 )) && test "${F4_INJECT_FULL:-0}" != 1; then exit 28; fi
stage=$(mktemp -d "$dest/job-XXXXXXXX")
cleanup() {
    if test -e "$stage/single.bin"; then unlink "$stage/single.bin"; fi
    rmdir "$stage"
}
trap cleanup EXIT
winpath=${stage//\//\\}
FEX /usr/lib/wine/wine64 'C:\7-Zip\7z.exe' x 'C:\work\mixed.zip' "-oC:\\$winpath" single.bin -bd -bso1 -mmt=1 &
pid=$!
echo "$pid $stage" >"$XDG_RUNTIME_DIR/live.new"
mv "$XDG_RUNTIME_DIR/live.new" "$XDG_RUNTIME_DIR/live"
wait "$pid"
bash /run/fex/sink.sh "$stage/single.bin" "$dest/single.bin" \
    "$(cut -c1-64 work/members.sha256)" 268435456
