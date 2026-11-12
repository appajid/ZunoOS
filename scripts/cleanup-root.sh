#!/bin/sh
# Delete only a task-created root directory, and never recurse into mounted filesystems.
set -eu
[ "$(uname -s)" = Linux ] || { echo 'cleanup requires Linux mount inspection' >&2; exit 1; }
[ "$#" = 1 ] || exit 2
root=$1
case "$root" in /var/tmp/zuno-root.*|/var/tmp/zuno-compiler.*) ;; *) echo 'refusing unexpected cleanup path' >&2; exit 2 ;; esac
name=${root#/var/tmp/}
case "$name" in */*) echo 'refusing nested cleanup path' >&2; exit 2 ;; esac
[ ! -L "$root" ] || { echo 'refusing symlinked root' >&2; exit 1; }
[ -e "$root" ] || exit 0
[ -d "$root" ] || exit 1
mounts=$(findmnt --kernel --raw --noheadings --output TARGET) || { echo 'cannot inspect mounts' >&2; exit 1; }
while IFS= read -r target; do
    case "$target" in "$root"|"$root"/*) echo "cleanup deferred: mount remains at $target" >&2; exit 1 ;; esac
done <<EOF
$mounts
EOF
rm -rf -- "$root"

