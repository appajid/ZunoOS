#!/bin/sh
set -eu
a=$1;E=evidence/m13-r16;bin=build/m13-r16-$a/tools/m13-probe;sdk=/var/tmp/zuno-compiler.m4-$a
cmp "$bin" "$sdk/src-m13-probe-r1/target/release/zuno-m13-probe"
for f in Cargo.toml Cargo.lock .cargo/config.toml src/main.rs;do cmp "tests/m13/probe/$f" "$sdk/src-m13-probe-r1/$f";done
chroot "$sdk" readelf -W -l /src-m13-probe-r1/target/release/zuno-m13-probe > "$E/$a-probe-program-headers.txt"
python3 - "$a" <<'PY'
from pathlib import Path
import sys,json,re,hashlib
arch=sys.argv[1];E=Path('evidence/m13-r16');D=Path(f'build/m13-r16-{arch}');p=D/'tools/m13-probe';b=p.read_bytes();assert len(b)<=512*1024
s=(E/f'{arch}-probe-program-headers.txt').read_text();loads=[x for x in s.splitlines() if x.strip().startswith('LOAD')];assert loads and all(not ('W' in ''.join(x.split()[6:-1]) and 'E' in ''.join(x.split()[6:-1])) for x in loads)
assert 'GNU_RELRO' in s and 'GNU_STACK' in s
stack=next(x for x in s.splitlines() if 'GNU_STACK' in x);assert 'E' not in stack.split()[6:-1]
if arch=='arm64':assert all(int(x.split()[-1],16)<=4096 for x in loads)
log=Path(f'evidence/m13-r2/{arch}-reused-probe-build.log').read_text();assert '2 passed; 0 failed' in log and 'Finished `release`' in log
assert (D/'tools/agent.sh').read_bytes()==Path('tests/m13/agent-native-resume-lpc-final.sh').read_bytes()
(E/f'{arch}-probe-qualification.json').write_text(json.dumps({'result':'verified','bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'two_unit_tests_native_ABI':True,'source_and_build_binary_identical':True,'bounded_size_and_ELF_protections':True},indent=2)+'\n')
print('M13_PROBE_QUALIFIED',arch)
PY
