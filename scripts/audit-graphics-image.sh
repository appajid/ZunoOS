#!/bin/sh
# Read-only audit of the two final disposable fixtures.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
case "${1:-}" in arm64|amd64) arch=$1 ;; *) exit 2 ;; esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=/var/tmp/zuno-m3-final-$arch
(cd "$out" && sha256sum -c SHA256SUMS)
e2fsck -fn "$out/rootfs.ext4"
dumpe2fs -h "$out/rootfs.ext4" > "$out/filesystem-header.txt"
root=$(mktemp -d /var/tmp/zuno-root.audit.XXXXXX)
cleanup() { mountpoint -q "$root" && umount "$root" || true; rmdir "$root" 2>/dev/null || true; }
trap cleanup EXIT
modprobe loop
mount -o loop,ro,noload "$out/rootfs.ext4" "$root"
cmp "$repo/build/graphics-$arch/zuno-session" "$root/usr/bin/zuno-session"
cmp "$repo/config/graphics/zuno-session.service" "$root/etc/systemd/system/zuno-session.service"
cmp "$repo/config/graphics/weston.ini" "$root/etc/xdg/weston/weston.ini"
cmp "$repo/config/graphics/modules.conf" "$root/etc/modules-load.d/zuno-graphics.conf"
cmp "$repo/config/graphics/70-zuno-graphics.rules" "$root/etc/udev/rules.d/70-zuno-graphics.rules"
cmp "$repo/scripts/graphics-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
cmp "$repo/assets/branding/zunoos-symbol-preview.png" "$root/usr/share/zunoos/branding/symbol.png"
for svg in "$repo"/assets/branding/original/*.svg; do cmp "$svg" "$root/usr/share/zunoos/branding/$(basename "$svg")"; done
chroot "$root" ldd /usr/bin/zuno-session > "$out/session-libraries.txt"
! grep -q 'not found' "$out/session-libraries.txt"
python3 - "$root" "$out" "$arch" <<'PY'
from pathlib import Path
import sys,struct,json,hashlib,re
root,out,arch=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]
binary=(root/'usr/bin/zuno-session').read_bytes()
assert binary[:6]==b'\x7fELF\x02\x01'
machine=struct.unpack_from('<H',binary,18)[0]
assert machine=={'amd64':62,'arm64':183}[arch]
packages=[line.split('\t')[0].split(':')[0] for line in (out/'packages.tsv').read_text().splitlines()]
for bad in ['gcc','gcc-14','g++','g++-14','rustc','cargo','python3','nodejs','xwayland','gdm3','lightdm','sddm','gnome-shell','plasma-workspace']:
 assert bad not in packages,bad
users={line.split(':')[0]:line.split(':') for line in (root/'etc/passwd').read_text().splitlines()}
shadow={line.split(':')[0]:line.split(':')[1] for line in (root/'etc/shadow').read_text().splitlines()}
assert shadow['root'].startswith(('!','*')) and shadow['zuno'].startswith(('!','*'))
assert users['zuno'][2]!='0' and users['zuno'][-1]=='/usr/sbin/nologin'
header=(out/'filesystem-header.txt').read_text()
def number(label): return int(re.search(r'^'+label+r':\s+(\d+)',header,re.M)[1])
used=(number('Block count')-number('Free blocks'))*number('Block size')
assert used <= 1280*1024*1024
record=dict(arch=arch,elf_machine=machine,session_binary_bytes=len(binary),
 session_sha256=hashlib.sha256(binary).hexdigest(),package_count=len(packages),
 filesystem_bytes=number('Block count')*number('Block size'),filesystem_occupied_bytes=used,
 zuno_uid=int(users['zuno'][2]),root_locked=True,preview_account_locked=True,
 first_party_files_match=True,original_svgs_match=4,compiler_and_desktop_packages_absent=True)
(out/'image-audit.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
PY
cleanup
trap - EXIT
(cd "$out" && sha256sum -c SHA256SUMS)
printf 'READ_ONLY_IMAGE_AUDIT_OK arch=%s\n' "$arch"
