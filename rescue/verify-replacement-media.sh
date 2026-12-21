#!/bin/sh
# The operator selects a read-only replacement disk and its bootstrap approval.
set -eu
if [ "$#" != 2 ] || [ ! -b "$1" ] || [ -L "$1" ]; then
    echo 'CA_REPLACEMENT_REFUSED expected a block device and bootstrap signature' >&2
    exit 2
fi
if [ "$(blockdev --getro "$1")" != 1 ]; then
    echo 'CA_REPLACEMENT_REFUSED media must be read only' >&2
    exit 2
fi
size=$(blockdev --getsize64 "$1")
expected=$(/usr/bin/zuno-rescue-verify verify-rescue-replacement "$2" "$size") || exit 2
actual=$(sha256sum "$1")
actual=${actual%% *}
if [ "$actual" != "$expected" ]; then
    echo 'CA_REPLACEMENT_REFUSED media-digest' >&2
    exit 2
fi
echo "CA_REPLACEMENT_RESCUE_MEDIA_VERIFIED sha256=$actual"
