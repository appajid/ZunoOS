#!/bin/bash
set -euo pipefail
export DM_DISABLE_UDEV=1
L=$(losetup --find --show --read-only --partscan build/m149-r1-arm64/candidate.img);s=$(mktemp -d);map=zuno-m149-inspect-$$
cleanup(){ mountpoint -q "$s" && umount "$s"||:;cryptsetup close "$map" 2>/dev/null||:;losetup -d "$L";rmdir "$s";};trap cleanup EXIT
printf 'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef' | cryptsetup open --readonly --key-file - "${L}p6" "$map";dmsetup mknodes "$map";mount -o ro,noload "/dev/mapper/$map" "$s"
python3 - "$s" <<'PY'
from pathlib import Path
import sys,json
sys.path.insert(0,'scripts');from m149_state import snapshot
root=Path(sys.argv[1]);r=snapshot(root);b=json.loads(Path('evidence/m14.9-r1/arm64-candidate-before-state.json').read_text())
for n in sorted(set(r['user_tree'])|set(b['user_tree'])):
 if r['user_tree'].get(n)!=b['user_tree'].get(n):
  print(n,b['user_tree'].get(n),r['user_tree'].get(n))
  p=root/'zuno-user'/n
  if p.is_file() and p.stat().st_size<4096:print(repr(p.read_bytes()))
Path('evidence/m14.9-r1/arm64-candidate-state-observed.json').write_text(json.dumps(r,indent=2)+'\n')
PY
