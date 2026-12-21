#!/bin/sh
# Use the compiled updater for slot A too. Never inherit the template's old worker.
set -eu
test "$#" = 2
test -d "$1/usr/lib/zunoos"
test -f "$2"
test ! -L "$2"
target="$1/usr/lib/zunoos/zuno-update"
test -f "$target"
test ! -L "$target"
install -m755 "$2" "$target"
cmp "$2" "$target"
sha256sum "$target"
