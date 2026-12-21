#!/bin/sh
set -eu
a=$1
# The existing systemd StateDirectory contract normalizes group ownership on
# first desktop startup. Record its actual installed group, not the seed GID.
unsquashfs -cat "build/m12-k734r2-$a/root-v1.squashfs" etc/group > "evidence/m12-k734r2/$a-payload-groups.txt"
unsquashfs -cat "build/m12-k734r2-$a/root-v1.squashfs" etc/systemd/system/zuno-session.service > "evidence/m12-k734r2/$a-payload-session.service"
python3 - "$a" <<'PY'
from pathlib import Path
import json,sys
a=sys.argv[1];E=Path('evidence/m12-k734r2');s=(E/f'{a}-payload-session.service').read_text()
assert 'Group=video\n' in s and 'StateDirectory=zuno-user\n' in s
groups={x.split(':')[0]:int(x.split(':')[2]) for x in (E/f'{a}-payload-groups.txt').read_text().splitlines() if x}
(E/f'{a}-first-boot-ownership-contract.json').write_text(json.dumps({'session_group':'video','session_gid':groups['video'],'behavior':'systemd StateDirectory normalizes the seeded directory to the configured service group on first desktop startup; subsequent update tests require exact unchanged metadata'},indent=2)+'\n')
PY
