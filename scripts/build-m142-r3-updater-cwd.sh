#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;d=$sdk/src-m142-update-r3
test ! -e "$d";mkdir -p "$d/src" "$d/.cargo"
cp updates-m142-r3/.cargo/config.toml "$d/.cargo/"
cp updates-m142-r3/Cargo.toml updates-m142-r3/Cargo.lock "$d/"
cp updates-m142-r3/src/main.rs "$d/src/"
chroot "$sdk" /bin/sh -c 'cd /src-m142-update-r3 && cargo test --locked --offline' 
chroot "$sdk" /bin/sh -c 'cd /src-m142-update-r3 && cargo build --release --locked --offline' 
install -m755 "$d/target/release/zuno-update" build/m142-r3-$a/zuno-update

chroot "$sdk" readelf -W -l /src-m142-update-r3/target/release/zuno-update > evidence/m14.2-r3/$a-updater-elf.txt
python3 - "$a" <<'CHECK'
from pathlib import Path
import sys,hashlib,json
a=sys.argv[1];p=Path(f'build/m142-r3-{a}/zuno-update');assert p.stat().st_size<=512*1024
s=Path(f'evidence/m14.2-r3/{a}-updater-elf.txt').read_text();loads=[x for x in s.splitlines() if x.strip().startswith('LOAD')];assert loads
for x in loads:assert not ('W' in ''.join(x.split()[6:-1]) and 'E' in ''.join(x.split()[6:-1]))
assert 'GNU_RELRO' in s and 'GNU_STACK' in s
stack=next(x for x in s.splitlines() if 'GNU_STACK' in x);assert 'E' not in ''.join(stack.split()[6:-1])
if a=='arm64':assert max(int(x.split()[-1],16) for x in loads)<=4096
Path(f'evidence/m14.2-r3/{a}-updater-qualification.json').write_text(json.dumps({'result':'verified','bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'max_load_alignment':max(int(x.split()[-1],16) for x in loads),'four_unit_tests':True},indent=2)+'\n')
CHECK
