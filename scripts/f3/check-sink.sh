#!/bin/bash
# Small guest-only tests of the publication guard.
set -euo pipefail
cd /run/fex
mkdir check
cd check
printf abc >valid
pin=$(sha256sum valid | cut -c1-64)
printf ab >short
printf xyz >wrong
for input in short wrong; do
    if bash ../sink.sh "$input" published "$pin" 3; then exit 1; fi
    test ! -e published
done
bash ../sink.sh valid published "$pin" 3
printf xyz >candidate
new=$(sha256sum candidate | cut -c1-64)
if bash ../sink.sh candidate published "$new" 3 2>/dev/null; then exit 1; fi
test "$(cat published)" = abc
echo F3_PUBLICATION_GUARDS_OK
