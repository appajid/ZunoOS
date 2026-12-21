#!/bin/bash
set -Eeuo pipefail
test "$(id -u)" = 992
cd "$WINEPREFIX/drive_c"
test ! -e ../dosdevices/z:
d=$XDG_RUNTIME_DIR
mark() { echo "$1 $(cut -d' ' -f1 /proc/uptime) ${2:-}" >>"$d/phases"; }
trap 'mark ERROR "$LINENO"' ERR
await_event() {
    for i in {1..1200}; do if test -e "$d/$1"; then return; fi; sleep .1; done
    return 1
}
sha256sum -c "$HOME/checksums"
cp -R /run/fex/pack/usr/share/zunoos/compat/notepad editor
chmod -R u+w editor
(cd editor; tr '\t' ' ' <manifest.tsv |sed 's/ /  /' |sha256sum --quiet -c -)
for app in editor/notepad++.exe 7-Zip/7zFM.exe 7-Zip/7z.exe; do
    pos=$(od -An -tu4 -j60 -N4 "$app")
    test "$(od -An -tx1 -j"$pos" -N6 "$app" | tr -d ' ')" = 504500006486
    sha256sum "$app" >> "$d/binaries"
done
mark PE_AMD64
printf 'draft' >work/four.txt
mkdir out retry
for path in small out retry; do printf untouched >"$path/keep.txt"; done
check_clean() {
    test ! -e "$1/single.bin"
    test -z "$(find "$1" -mindepth 1 ! -name keep.txt -print -quit)"
    test "$(cat "$1/keep.txt")" = untouched
}
editor() {
    FEX /usr/lib/wine/wine64 'C:\editor\notepad++.exe' -multiInst -noPlugin -nosession 'C:\work\four.txt' >>"$d/editor.log" 2>&1 &
    edit=$!
}
FEX /usr/lib/wine/wine64 'C:\7-Zip\7zFM.exe' 'C:\work\mixed.zip' >"$d/gui.log" 2>&1 &
gui=$!
await_event edit
editor
mark EDIT "$edit"
await_event go
job=/run/fex/extract.sh
# Interrupt the actual Windows extractor once it has produced partial output.
bash "$job" out >"$d/interrupt.log" 2>&1 &
worker=$!
for i in {1..120}; do
    test ! -s "$d/live" || break
    kill -0 "$worker"
    sleep .05
done
read -r pid stage <"$d/live"
for i in {1..900}; do
    if test -f "$stage/single.bin" && (( $(stat -c %b "$stage/single.bin") >= 8192 )); then break; fi
    sleep .02
done
test "$(cat /proc/$pid/comm)" = 7z.exe
kill -STOP "$pid"
sleep .1
extent=$(stat -c %s "$stage/single.bin")
blocks=$(stat -c %b "$stage/single.bin")
mark PARTIAL "$pid $extent $blocks"
test "$blocks" -gt 0
# Windows pre-sizes this entry. Check actual storage and content while stopped.
test "$blocks" -lt 524288
bad=$(sha256sum "$stage/single.bin" |cut -c1-64)
test "$bad" != "$(cut -c1-64 work/members.sha256)"
if bash /run/fex/sink.sh "$stage/single.bin" out/single.bin "$(cut -c1-64 work/members.sha256)" 268435456; then exit 1; fi
mark REJECT_PARTIAL "$bad"
test ! -e out/single.bin
kill -KILL "$pid"
rc=0
wait "$worker" || rc=$?
test "$rc" = 137
check_clean out
mark INTERRUPTED "$rc"
# Ordinary admission, then inject a write failure with admission suppressed.
rc=0
bash "$job" small >"$d/pre.log" 2>&1 || rc=$?
test "$rc" = 28
check_clean small
mark REFUSED "$rc"
rc=0
F4_INJECT_FULL=1 bash "$job" small >"$d/full.log" 2>&1 || rc=$?
mark WRITE_FAIL "$rc"
test "$rc" = 2
grep -Eiq 'not enough space|no space left|disk full|0x80070070' "$d/full.log"
check_clean small
mark CLEAN
for dest in out retry; do
    mark START_$dest
    bash "$job" "$dest" >"$d/$dest.log" 2>&1
    grep -q 'Everything is Ok' "$d/$dest.log"
    (cd "$dest"; sha256sum -c ../work/members.sha256; test "$(cat keep.txt)" = untouched)
    test -z "$(find "$dest" -name 'job-*' -print -quit)"
    mark OK_$dest
done
rc=0
bash "$job" out >"$d/noreplace.log" 2>&1 || rc=$?
test "$rc" = 17
sha256sum out/single.bin retry/single.bin work/mixed.zip >"$d/hashes"
kill -0 "$edit" "$gui"
mark DONE "$rc"
wait "$edit"
mark EDIT_CLOSED
await_event reopen
editor
mark REOPEN "$edit"
wait "$edit"
mark EDIT_EXIT
wait "$gui"
timeout 35 FEX /usr/lib/wine/wineserver64 -w
mark CLOSED
