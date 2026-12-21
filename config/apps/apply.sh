#!/bin/sh
# Write ZunoOS overrides for Debian's app entries: functional names, ZunoOS
# icons, and hidden helper entries. Entries in DEST win over SRC
# (/usr/local/share/applications comes before /usr/share/applications).
#   apply.sh SRC_DIR DEST_DIR [strict]
set -eu
here=$(dirname "$0"); src=$1; dest=$2; strict=${3:-}
mkdir -p "$dest"
grep -v '^\s*#' "$here/names.tsv" | while IFS="$(printf '\t')" read -r id name icon; do
  [ -n "$id" ] || continue
  if [ ! -f "$src/$id.desktop" ]; then
    [ -z "$strict" ] || { echo "app $id is missing" >&2; exit 1; }
    continue
  fi
  sed -e "s/^Name=.*/Name=$name/" -e '/^Name\[/d' \
      ${icon:+-e "s/^Icon=.*/Icon=$icon/"} "$src/$id.desktop" > "$dest/$id.desktop"
done
grep -v '^\s*#' "$here/hidden.list" | sed '/^\s*$/d' | while read -r id; do
  [ -f "$src/$id.desktop" ] || continue
  sed '/^NoDisplay=/d' "$src/$id.desktop" | sed '/^\[Desktop Entry\]$/a NoDisplay=true' > "$dest/$id.desktop"
done
