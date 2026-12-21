#!/bin/bash
set -euo pipefail
a=$1;D=build/m147-r2-$a;E=evidence/m14.7-r1
L=$(losetup --find --show --partscan build/m147-r2-stage-$a/stage.img);part=$L;[ "$a" != amd64 ] || part=${L}p1
r=$(mktemp -d);mount "$part" "$r";cleanup(){ umount "$r";losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mkdir "$D/tools"
cp "$r/usr/lib/zunoos/qa/runtime-probe" "$D/tools/runtime-probe"
cp "$r/usr/lib/zunoos/qa/notify-owner-m146-r4" "$D/tools/notify-owner"
install -m555 tests/m147-r2/agent-r2.sh "$D/tools/agent.sh"
install -m555 tests/m147-r2/bus-policy-r2.sh "$D/tools/bus-policy.sh"
install -m555 tests/m145/lifecycle-r2.sh "$D/tools/lifecycle.sh"
install -m555 tests/m147-r2/isolation-r2.sh "$D/tools/isolation.sh"
chmod 555 "$D/tools/"*
(cd "$D/tools";sha256sum agent.sh bus-policy.sh lifecycle.sh isolation.sh runtime-probe notify-owner > SHA256SUMS)
chmod 444 "$D/tools/SHA256SUMS"

python3 - "$r" "$a" <<'PY'
from pathlib import Path
import sys,shutil,json
r=Path(sys.argv[1]);removed=[]
paths=['usr/lib/zunoos/m9-test-agent','usr/lib/zunoos/m110-test-agent','usr/lib/zunoos/m109-notify-test','usr/lib/zunoos/m110-a11y-gui','usr/lib/zunoos/m110-a11y-denied','usr/lib/zunoos/ipc-check','usr/lib/zunoos/shell-probe','usr/lib/zunoos/boot-evidence','usr/lib/zunoos/qa','etc/systemd/system/zunoos-boot-evidence.service','etc/systemd/system/zunoos-boot-evidence.timer','etc/systemd/system/zuno-m9-test.service','etc/systemd/system/zuno-test.service','etc/systemd/system/m110-test-agent.service']
for p in (r/'etc/systemd/system').rglob('*'):
 if p.is_symlink() and p.name in ['zuno-m9-test.service','zuno-test.service','m110-test-agent.service','zunoos-boot-evidence.service','zunoos-boot-evidence.timer']:
  p.unlink();removed.append(str(p.relative_to(r)))
fstab=r/'etc/fstab';lines=fstab.read_text().splitlines(keepends=True);qa=[l for l in lines if l.split()[:2]==['m9bundles','/state/inbox']];assert len(qa)==1
fstab.write_text(''.join(l for l in lines if l not in qa));removed.append('etc/fstab:required m9bundles test mount')
for n in paths:
 p=r/n
 if p.is_dir():shutil.rmtree(p);removed.append(n)
 elif p.exists() or p.is_symlink():p.unlink();removed.append(n)
Path(f'evidence/m14.7-r2/{sys.argv[2]}-removed.json').write_text(json.dumps(removed,indent=2)+'\n')
PY
chroot "$r" systemd-analyze verify zuno-update-health.service zuno-session.service zuno-app.service > "$E/$a-unit-verify.txt" 2>&1
cleanup;trap - EXIT
