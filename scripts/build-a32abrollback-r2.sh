#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a;d=$sdk/src-a32abrollback-r2-updater
 test ! -e "$d";mkdir -p "$d/src" "$d/.cargo"
 cp updates-a32abrollback-r2/.cargo/config.toml "$d/.cargo/"
 cp updates-a32abrollback-r2/Cargo.toml updates-a32abrollback-r2/Cargo.lock "$d/"
 cp evidence/a3.2-abrollback-r1/old-order-regression-model.rs "$d/src/main.rs"
 set +e
 chroot "$sdk" sh -c 'cd /src-a32abrollback-r2-updater && cargo test --locked --offline worker_completion_between_receipt_read_and_inactivity_is_accepted' > "evidence/a3.2-abrollback-r2/$a-old-order-regression.log" 2>&1
 r=$?;set -e;test "$r" = 101
 cp updates-a32abrollback-r2/src/main.rs "$d/src/main.rs"
 chroot "$sdk" sh -c 'cd /src-a32abrollback-r2-updater && cargo test --locked --offline && cargo build --release --locked --offline' > "evidence/a3.2-abrollback-r2/$a-fixed-native-build.log" 2>&1
 install -m755 "$d/target/release/zuno-update" "build/a32abrollback-r2-$a/zuno-update"
 chroot "$sdk" readelf -W -l /src-a32abrollback-r2-updater/target/release/zuno-update > "evidence/a3.2-abrollback-r2/$a-updater-elf.txt"
 python3 - "$a" <<'PY'
from pathlib import Path
import sys,json,hashlib
a=sys.argv[1];E=Path('evidence/a3.2-abrollback-r2');p=Path('build/a32abrollback-r2-'+a)/'zuno-update';assert p.stat().st_size<=512*1024
s=(E/(a+'-updater-elf.txt')).read_text();loads=[x for x in s.splitlines() if x.strip().startswith('LOAD')];assert loads and 'GNU_RELRO' in s and 'GNU_STACK' in s
assert all(not ('W' in ''.join(x.split()[6:-1]) and 'E' in ''.join(x.split()[6:-1])) for x in loads)
assert 'E' not in ''.join(next(x for x in s.splitlines() if 'GNU_STACK' in x).split()[6:-1])
if a=='arm64':assert max(int(x.split()[-1],16) for x in loads)<=4096
assert '13 passed; 0 failed' in (E/(a+'-fixed-native-build.log')).read_text()
(E/(a+'-updater-qualification.json')).write_text(json.dumps({'result':'verified','bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'unit_tests':13,'old_order_race_model_failed_as_expected':True,'native_build':True,'ELF_security_checks':True})+'\n')
PY
done
