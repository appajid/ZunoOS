#!/bin/sh
# Normal operator entry point for media with a compiled-in rescue-role verifier.
set -eu
/usr/bin/zuno-rescue-verify verify-rescue-pin
exec /usr/bin/zuno-provision-core "$@"
