#!/bin/bash
# Only the known QA member. Publishing is atomic and never replaces another file.
set -euo pipefail
staged=$1
dest=$2
expected=$3
bytes=$4
[[ "$expected" =~ ^[0-9a-f]{64}$ && "$bytes" =~ ^[1-9][0-9]*$ ]]
test -f "$staged" && test ! -L "$staged" || exit 1
test "$(stat -c %s "$staged")" = "$bytes"
test "$(sha256sum "$staged" | cut -c1-64)" = "$expected"
sync -d "$staged"
ln -T "$staged" "$dest"
unlink "$staged"
