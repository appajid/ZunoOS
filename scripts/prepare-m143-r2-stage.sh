#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;d=build/m143-r2-$a;e=evidence/m14.3-r2
for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
src=$sdk/src-m143-r2;test ! -e "$src";mkdir "$src"
cp tests/m143/runtime-probe-r2.rs "$src/"
chroot "$sdk" rustc --edition=2024 /src-m143-r2/runtime-probe-r2.rs -o /src-m143-r2/runtime-probe -l c -C opt-level=z -C lto=fat -C codegen-units=1 -C panic=abort -C strip=symbols -C link-arg=-Wl,-z,max-page-size=4096 -C link-arg=-Wl,-z,separate-code
install -m755 "$src/runtime-probe" "$d/runtime-probe"
chroot "$sdk" readelf -W -l /src-m143-r2/runtime-probe > "$e/$a-probe-elf.txt"
python3 - "$a" <<'PY'
import sys,json,hashlib
from pathlib import Path
a=sys.argv[1];p=Path(f'build/m143-r2-{a}/runtime-probe');s=Path(f'evidence/m14.3-r2/{a}-probe-elf.txt').read_text();loads=[x for x in s.splitlines() if x.strip().startswith('LOAD')]
assert p.stat().st_size<=256*1024,p.stat().st_size
assert loads and max(int(x.split()[-1],16) for x in loads)<=4096
assert all(not ('W' in ''.join(x.split()[6:-1]) and 'E' in ''.join(x.split()[6:-1])) for x in loads)
assert 'GNU_RELRO' in s and 'E' not in ''.join(next(x for x in s.splitlines() if 'GNU_STACK' in x).split()[6:-1])
Path(f'evidence/m14.3-r2/{a}-probe-build.json').write_text(json.dumps({'result':'verified','bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_sha256':hashlib.sha256(Path('tests/m143/runtime-probe-r2.rs').read_bytes()).hexdigest(),'4KiB_WX_NX_RELRO':True},indent=2)+'\n')
PY
cp build/m142-r5-$a/zuno-update "$d/zuno-update";chmod 755 "$d/zuno-update"
L=$(losetup --find --show --partscan build/m143-r2-stage-$a/stage.img);part=$L
[ "$a" != amd64 ] || part=${L}p1
r=$(mktemp -d);mount "$part" "$r"
cleanup(){ umount "$r";losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mkdir -p "$r/usr/lib/zunoos/qa"
install -m755 "$d/runtime-probe" "$r/usr/lib/zunoos/qa/runtime-probe"
install -m755 tests/m143/session-isolation-r2.sh "$r/usr/lib/zunoos/qa/session-isolation-r2"
cp build/m143-r2-common/zuno-session-isolation_0.14.3+qa1_all.deb "$r/tmp/m143.deb"
chroot "$r" dpkg --force-confnew -i /tmp/m143.deb
rm "$r/tmp/m143.deb"
chroot "$r" systemd-analyze verify zuno-app.service zuno-session.service > "$e/$a-unit-verify.txt" 2>&1
cleanup;trap - EXIT
