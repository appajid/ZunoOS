#!/bin/sh
# Only replace identical copies inside a disposable prefix. Originals stay read-only.
set -eu
cd "$WINEPREFIX/drive_c/windows/system32"
n=0
for file in *.dll *.exe *.tlb; do
  src=/usr/lib/x86_64-linux-gnu/wine/x86_64-windows/$file
  if [ -f "$src" ] && [ ! -L "$file" ] && cmp -s "$src" "$file"; then
    ln -s "$src" "$file.fex-link"
    mv -T "$file.fex-link" "$file"
    n=$((n+1))
  fi
done
echo "SHARED_SYSTEM_FILES=$n"
du -sk "$WINEPREFIX"

