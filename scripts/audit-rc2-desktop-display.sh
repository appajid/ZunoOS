#!/bin/bash
# Compare mounted read-only file trees, including metadata and regular contents.
set -euo pipefail
arch=$1
old=/mnt/previous/$arch/managed-alpha.squashfs
new=/alpha/$arch/desktop-fix.squashfs
stage=$(mktemp -d)
mkdir "$stage/signed" "$stage/fixed"
trap 'umount "$stage/fixed" "$stage/signed"; rmdir "$stage"/{fixed,signed} "$stage"' EXIT
mount -t squashfs -o loop,ro "$old" "$stage/signed"
mount -t squashfs -o loop,ro "$new" "$stage/fixed"
python3 - "$stage" "$arch" <<'PY'
import filecmp
import os
from pathlib import Path
import stat
import sys
stage = Path(sys.argv[1])
def inventory(root):
    paths = {}
    for directory, dirs, files in os.walk(root):
        for name in dirs + files:
            path = Path(directory, name)
            paths[path.relative_to(root)] = path
    return paths
old = inventory(stage / 'signed')
new = inventory(stage / 'fixed')
expected = {Path('usr/lib/zunoos/start-weston'): Path('config/desktop-display/start-weston'),
            Path('etc/systemd/system/zuno-session.service.d/zzz-rc2-display.conf'): Path('config/desktop-display/compositor.conf')}
assert old.keys() <= new.keys() and new.keys() - old.keys() == expected.keys()
for name, source in expected.items():
    assert filecmp.cmp(new[name], Path('/mnt/zuno') / source, shallow=False)
for name, left in old.items():
    right = new[name]
    a, b = left.lstat(), right.lstat()
    assert (a.st_mode, a.st_uid, a.st_gid, a.st_rdev) == (b.st_mode, b.st_uid, b.st_gid, b.st_rdev), name
    if stat.S_ISLNK(a.st_mode):
        assert os.readlink(left) == os.readlink(right), name
    elif stat.S_ISREG(a.st_mode):
        assert filecmp.cmp(left, right, shallow=False), name
print(f'RC2_DESKTOP_TREE_MATCH arch={sys.argv[2]} existing={len(old)} added={len(expected)}')
PY
