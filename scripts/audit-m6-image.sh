#!/bin/sh
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
arch=$1; out=$2
case "$arch:$out" in arm64:/var/tmp/zuno-m6-final-arm64|amd64:/var/tmp/zuno-m6-final-amd64) ;; *) exit 2 ;; esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
(cd "$out" && sha256sum -c SHA256SUMS)
e2fsck -fn "$out/rootfs.ext4"
dumpe2fs -h "$out/rootfs.ext4" > "$out/filesystem-header.txt"
root=$(mktemp -d /var/tmp/zuno-root.m6audit.XXXXXX)
cleanup() { mountpoint -q "$root" && umount "$root" || true; rmdir "$root" 2>/dev/null || true; }
trap cleanup EXIT
mount -o loop,ro,noload "$out/rootfs.ext4" "$root"
cmp "$repo/build/m6-$arch/zuno-settings" "$root/usr/share/zuno/sample-bundle/zuno-settings"
cmp "$repo/build/m6-$arch/zuno-settings" "$root/usr/lib/zunoos/zuno-picker"
cmp "$repo/build/m6-$arch/zuno-settings" "$root/usr/lib/zunoos/zuno-shell"
cmp "$repo/build/m6-$arch/shell-probe" "$root/usr/lib/zunoos/shell-probe"
cmp "$repo/build/m6-$arch/zuno-app-runtime" "$root/usr/bin/zuno-app-runtime"
cmp "$repo/build/m4-$arch/zuno-platform" "$root/usr/bin/zuno-platform"
cmp "$repo/scripts/desktop-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
cmp "$repo/scripts/wayland-access.sh" "$root/usr/lib/zunoos/wayland-access"
for f in "$repo"/config/apps/*.service; do [ "$(basename "$f")" = zuno-first-app.service ] || cmp "$f" "$root/etc/systemd/system/$(basename "$f")"; done
cmp "$repo/config/platform/zuno-platform.service" "$root/etc/systemd/system/zuno-platform.service"
cmp "$repo/config/graphics/zuno-session.service" "$root/etc/systemd/system/zuno-session.service"
cmp "$repo/config/graphics/modules.conf" "$root/etc/modules-load.d/zuno-graphics.conf"
cmp "$repo/config/graphics/70-zuno-graphics.rules" "$root/etc/udev/rules.d/70-zuno-graphics.rules"
for f in "$repo"/assets/branding/original/*.svg; do cmp "$f" "$root/usr/share/zunoos/branding/$(basename "$f")"; done
cmp "$repo/assets/branding/zunoos-symbol-preview.png" "$root/usr/share/zunoos/branding/symbol.png"
for binary in /usr/share/zuno/sample-bundle/zuno-settings /usr/bin/zuno-app-runtime /usr/bin/zuno-platform; do chroot "$root" ldd "$binary"; done > "$out/libraries.txt"
! grep -q 'not found' "$out/libraries.txt"
python3 - "$root" "$out" "$arch" "$repo" <<'PY'
from pathlib import Path
import sys,json,re,struct,hashlib
root,out,arch,repo=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4])
pkg=[line.split('\t')[0].split(':')[0] for line in (out/'packages.tsv').read_text().splitlines()]
assert not set(pkg)&{'gcc','g++','gcc-14','g++-14','rustc','cargo','python3','nodejs','xwayland','gnome-shell','plasma-workspace'}
users={x.split(':')[0]:x.split(':') for x in (root/'etc/passwd').read_text().splitlines()}
shadow={x.split(':')[0]:x.split(':')[1] for x in (root/'etc/shadow').read_text().splitlines()}
for name in ['root','zuno','zuno-platform','zuno-denied','zuno-app']:assert shadow[name].startswith(('!','*'))
assert len({users[x][2] for x in ['zuno','zuno-platform','zuno-denied','zuno-app']})==4
assert all(users[x][2]!='0' and users[x][-1]=='/usr/sbin/nologin' for x in ['zuno','zuno-platform','zuno-denied','zuno-app'])
expected=(repo/'config/desktop/weston.ini').read_text()
assert (root/'etc/xdg/weston/weston.ini').read_text()==expected
assert (root/'etc/systemd/system/zuno-session.service.d/platform.conf').read_text()=='[Unit]\nWants=zuno-platform.service\nAfter=zuno-platform.service\n'
assert users['zuno-app'][2]=='993' and users['zuno'][2]=='996'
expected_policy=(repo/'config/platform/org.zunoos.Platform1.conf').read_text().replace('  <policy user="zuno"><allow send_destination="org.zunoos.Platform1"/></policy>','  <policy user="zuno"><allow send_destination="org.zunoos.Platform1"/></policy>\n  <policy user="zuno-app"><allow send_destination="org.zunoos.Platform1"/></policy>')
assert (root/'etc/dbus-1/system.d/org.zunoos.Platform1.conf').read_text()==expected_policy
assert not (root/'opt/zuno/apps/org.zunoos.Settings/1').exists()
expected_boot=(repo/'config/apps/zuno-first-app.service').read_text().replace('ExecStart=/usr/bin/zuno-app-runtime launch\n','')
assert (root/'etc/systemd/system/zuno-first-app.service').read_text()==expected_boot
assert not any(p.endswith('-dev') for p in pkg)
binaries={}
for name,path in [('zuno-settings','usr/share/zuno/sample-bundle/zuno-settings'),('zuno-platform','usr/bin/zuno-platform'),('zuno-app-runtime','usr/bin/zuno-app-runtime'),('shell-probe','usr/lib/zunoos/shell-probe')]:
 data=(root/path).read_bytes();assert data[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',data,18)[0]=={'amd64':62,'arm64':183}[arch]
 binaries[name]=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
header=(out/'filesystem-header.txt').read_text()
def number(k):return int(re.search('^'+k+r':\s+(\d+)',header,re.M)[1])
used=(number('Block count')-number('Free blocks'))*number('Block size');assert used<=1280*1048576
record=dict(arch=arch,binaries=binaries,package_count=len(pkg),filesystem_bytes=number('Block count')*number('Block size'),filesystem_occupied_bytes=used,locked_accounts=5,separate_nonroot_identities=4,original_svg_matches=4,production_files_match=True,compiler_packages_absent=True)
(out/'image-audit.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record))
PY
cleanup
trap - EXIT
(cd "$out" && sha256sum -c SHA256SUMS)
printf 'M6_READ_ONLY_IMAGE_AUDIT_OK arch=%s\n' "$arch"
