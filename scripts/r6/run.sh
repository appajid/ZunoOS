#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
test "$#" = 1 || { echo 'Choose preflight, create, resume, A or B.' >&2; exit 2; }
/usr/bin/shasum -a 256 --quiet -c SHA256SUMS
exec /opt/homebrew/bin/python3 -IB enroll.py "$1"
