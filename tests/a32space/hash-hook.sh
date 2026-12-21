#!/bin/sh
set -eu
echo SPACE_HASH_STARTED > /dev/console
exec /usr/lib/zunoos/space-real-sha256sum "$@"
