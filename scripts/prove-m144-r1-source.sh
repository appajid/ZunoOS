#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a
chroot "$sdk" sh -c 'cd /src-weston-m110 && cc -shared -fPIC -Os -Wall -Wextra -Wno-unused-parameter -I. -Idesktop-shell desktop-shell/shell.c desktop-shell/input-panel.c desktop-shell/desktop-protocol.c desktop-shell/input-protocol.c -o /out-m144-r1/baseline.so $(pkg-config --cflags --libs weston libweston-14) -lm && strip /out-m144-r1/baseline.so'
cmp "$sdk/out-m144-r1/baseline.so" build/m10.10-final-$a/desktop-shell.so
python3 - "$a" <<'PY'
from pathlib import Path
import sys,hashlib,json,difflib,struct
a=sys.argv[1];sdk=Path('/var/tmp/zuno-compiler.m4-'+a);old=sdk/'src-weston-m110';new=sdk/'src-weston-m144-r1';files={};changed=[]
for p in sorted(old.rglob('*')):
 if not p.is_file():continue
 q=new/p.relative_to(old);assert q.is_file();b=p.read_bytes();c=q.read_bytes();name=str(p.relative_to(old))
 if b!=c:changed.append(name)
 files[name]={'original_sha256':hashlib.sha256(b).hexdigest(),'patched_sha256':hashlib.sha256(c).hexdigest()}
assert changed==['desktop-shell/shell.c','desktop-shell/shell.h'],changed
patch=''.join(''.join(difflib.unified_diff((old/n).read_text().splitlines(True),(new/n).read_text().splitlines(True),fromfile='a/'+n,tofile='b/'+n)) for n in changed)
E=Path('evidence/m14.4-r1');(E/f'{a}-teardown.patch').write_text(patch)
for n in ['desktop-shell/shell.c','desktop-shell/shell.h']:
 (E/(a+'-'+Path(n).name)).write_bytes((new/n).read_bytes())
p=Path(f'build/m144-r1-{a}/desktop-shell.so');b=p.read_bytes();h=struct.unpack_from('<16sHHIQQQIHHHHHH',b);assert h[2]==(183 if a=='arm64' else 62);ph=[struct.unpack_from('<IIQQQQQQ',b,h[5]+i*h[9]) for i in range(h[10])];ld=[x for x in ph if x[0]==1]
assert ld and all(x[7]<=4096 and x[1]&3!=3 for x in ld);assert any(x[0]==0x6474e552 for x in ph) and any(x[0]==0x6474e551 and not x[1]&1 for x in ph)
baseline=Path(f'build/m10.10-final-{a}/desktop-shell.so').read_bytes();assert len(b)<=len(baseline)+32768 and len(b)<=256*1024
(E/f'{a}-module-provenance.json').write_text(json.dumps({'result':'verified','baseline_recompile_byte_identical':True,'original_baseline_sha256':hashlib.sha256(baseline).hexdigest(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'4KiB_WX_NX_RELRO':True,'files':files,'changed_files':changed},indent=2)+'\n')
PY
