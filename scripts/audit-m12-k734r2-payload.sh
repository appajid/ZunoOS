#!/bin/sh
set -eu
arch=$1;d=build/m12-k734r2-$arch;s=build/m12-k734r2-stage-$arch
L=$(losetup --find --show --read-only --partscan "$s/stage.img");p=$L;[ "$arch" != amd64 ]||p=${L}p1
r=$(mktemp -d)
trap 'mountpoint -q "$r"&&umount "$r"||:;losetup -d "$L";rmdir "$r"' EXIT
mount -o ro,noload "$p" "$r"
# The live fixture contains the installer, while system slots must exclude it.
cmp "$r/usr/lib/zunoos/zuno-install" "build/m12-bin-$arch/zuno-install"
sdk=/var/tmp/zuno-compiler.m4-arm64
cp "build/m12-bin-$arch/zuno-install" "$sdk/tmp/m12-audit-$arch"
chroot "$sdk" readelf -W -l "/tmp/m12-audit-$arch" > evidence/m12-k734r2/$arch-installer-elf.txt
unsquashfs -cat "$d/root-v1.squashfs" usr/lib/zunoos/m9-test-agent > evidence/m12-k734r2/$arch-agent-in-payload.sh
cmp tests/m12/agent.sh evidence/m12-k734r2/$arch-agent-in-payload.sh
unsquashfs -ll "$d/root-v1.squashfs" > evidence/m12-k734r2/$arch-system-file-list.txt
python3 - "$arch" "$r" <<'PY'
from pathlib import Path
import sys,json,re,hashlib,subprocess
arch=sys.argv[1];r=Path(sys.argv[2]);E=Path('evidence/m12-k734r2');files=(E/f'{arch}-system-file-list.txt').read_text();assert '/usr/lib/zunoos/zuno-install\n' not in files and '/usr/lib/zunoos/m12-install-fixture\n' not in files
assert '/usr/lib/wine/' not in files and 'qemu-x86_64' not in files and '/zuno-compat' not in files
expected=Path(f'build/m11-native-bins-{arch}/zuno-settings').read_bytes();assert (r/'usr/lib/zunoos/zuno-shell').read_bytes()==expected
binary=Path(f'build/m12-bin-{arch}/zuno-install');s=(E/f'{arch}-installer-elf.txt').read_text();assert 'GNU_RELRO' in s
for line in s.splitlines():
 if 'GNU_STACK' in line:assert ' RWE ' not in line
 if re.match(r'\s*LOAD\s',line):assert not ('RWE' in line or 'RW E' in line)
loads=[line for line in s.splitlines() if re.match(r'\s*LOAD\s',line)];alignment=max(int(x.split()[-1],16) for x in loads)
if arch=='arm64':assert alignment<=4096
assert binary.stat().st_size<=524288
pin=(r/'etc/zunoos/install-source.pin').read_text();source=Path(f'build/m12-k734r2-{arch}/base-image.sha256').read_text().split()[0];assert pin==f'{arch} {source}\n'
assert '/etc/systemd/system/m110-test-agent.service -> /dev/null' in files
(E/f'{arch}-elf-and-payload-audit.json').write_text(json.dumps({'result':'verified','helper_bytes':binary.stat().st_size,'helper_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'max_load_alignment':alignment,'desktop_matches_m11':True,'no_installer_in_installed_root':True,'no_wine_or_translation_in_installed_root':True,'source_pin_matches_template':True,'old_test_observer_masked':True},indent=2)+'\n')
print('M12_PAYLOAD_ELF_AUDIT_PASS',arch)
PY
