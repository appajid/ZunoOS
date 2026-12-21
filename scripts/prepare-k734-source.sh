#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
[ ! -e "$sdk/zuno-kernel734" ];mkdir "$sdk/zuno-kernel734"
python3 - <<'PY'
import json,hashlib
from pathlib import Path
r=json.loads(Path('evidence/m12/kernel-7.3.4-source-verified.json').read_text());assert r['signature_valid']
p=Path('cache/kernel-7.3.4/linux-7.3.4.tar.xz');assert hashlib.sha256(p.read_bytes()).hexdigest()==r['files'][p.name]['sha256']
PY
tar -xJf cache/kernel-7.3.4/linux-7.3.4.tar.xz -C "$sdk/zuno-kernel734" --strip-components=1
head -7 "$sdk/zuno-kernel734/Makefile"
mkdir -p /Volumes/Macintosh\ HD2/ZunoOS/work/m12-kernel734-inputs
for arch in arm64 amd64;do
 d=/Volumes/Macintosh\ HD2/ZunoOS/work/m12-kernel734-inputs
 unsquashfs -cat "build/m12-r13-$arch/root-v1.squashfs" "boot/config-6.12.107+deb13-$arch" > "$d/config-$arch-6.12"
 cp "$d/config-$arch-6.12" "$sdk/zuno-kernel734/config-$arch-baseline"
 python3 - "$arch" "$sdk/zuno-kernel734" <<'PY'
import json,sys
from pathlib import Path
a=sys.argv[1];d=Path(sys.argv[2]);p=Path('build/m10-ab2-arm64/module-profile.json' if a=='arm64' else 'build/m10-ab4-amd64/module-profile.json');r=json.loads(p.read_text());names=set(r['selected_modules'])
for f in r['retained_files']:names.add(Path(f).name.split('.ko')[0].replace('-','_'))
names.update(['dm_crypt','xts','aes_generic','nls_cp437','nls_ascii','nls_utf8','algif_skcipher','af_alg'])
(d/f'lsmod-{a}.txt').write_text('Module Size Used by\n'+''.join(f'{n} 16384 0\n' for n in sorted(names)))
PY
done
