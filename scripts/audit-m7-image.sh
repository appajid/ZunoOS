#!/bin/sh
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
[ "$#" = 2 ] || exit 2
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
base=$(realpath "$1");out=$(realpath "$2")
(cd "$out" && sha256sum -c SHA256SUMS)
before=$(sha256sum "$out/rootfs.ext4")
e2fsck -fn "$out/rootfs.ext4"
r=$(mktemp -d /var/tmp/zuno-m7-audit.XXXXXX);b=$(mktemp -d /var/tmp/zuno-m7-base.XXXXXX)
cleanup(){ mountpoint -q "$r" && umount "$r" || :;mountpoint -q "$b" && umount "$b" || :;rmdir "$r" "$b"; }
trap cleanup EXIT
mount -o loop,ro,noload "$out/rootfs.ext4" "$r"
mount -o loop,ro,noload "$base/rootfs.ext4" "$b"
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/bin/zuno-platform usr/bin/zuno-app-runtime usr/share/zuno/sample-bundle/zuno-settings etc/xdg/weston/weston.ini etc/systemd/system/zuno-session.service;do
 [ -f "$b/$f" ] || continue
 cmp "$r/$f" "$b/$f"
done
cmp "$r/usr/lib/zunoos/windows-workflow" "$repo/scripts/windows-workflow.sh"
cmp "$r/usr/lib/zunoos/boot-evidence" "$repo/scripts/windows-evidence.sh"
cmp "$r/etc/systemd/system/zuno-windows-test.service" "$repo/config/windows/zuno-windows-test.service"
cmp "$r/usr/share/zunoos/windows/7z2606-x64.exe" "$repo/cache/m7/7z2606-x64.exe"
[ ! -e "$r/etc/systemd/system/multi-user.target.wants/zuno-windows-test.service" ]
[ ! -e "$r/var/lib/zuno-windows/prefix" ]
chroot "$r" dpkg-query -W '-f=wine64 ${Version}\n' wine64 > "$out/wine-version.txt"
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\n' > "$out/package-sizes.tsv"
for who in root zuno zuno-platform zuno-denied zuno-app zuno-windows;do chroot "$r" passwd -S "$who";done > "$out/account-status.txt"
dumpe2fs -h "$out/rootfs.ext4" > "$out/filesystem-header.txt"
python3 - "$r" "$b" "$out" <<'PY'
from pathlib import Path
import sys,json,hashlib,re,struct
r,b,o=map(Path,sys.argv[1:])
def pk(p):return {a[0]:a[1:] for line in p.read_text().splitlines() if (a:=line.split('\t'))}
old,new=pk(o/'base-packages.tsv'),pk(o/'packages.tsv')
assert not old.keys()-new.keys();assert all(new[k]==v for k,v in old.items())
added=sorted(new.keys()-old.keys());assert 'wine64' in added and 'fonts-wine' in added
assert not any(':i386' in p or p.endswith('-dev') or p in ['wine32','xwayland','winetricks','python3'] for p in new)
assert (o/'wine-version.txt').read_text().strip()=='wine64 10.0~repack-6'
assert all(line.split()[1]=='L' for line in (o/'account-status.txt').read_text().splitlines())
passwd=(r/'etc/passwd').read_text();assert re.search(r'^zuno-windows:x:992:\d+:.*:/usr/sbin/nologin$',passwd,re.M)
exe=(r/'usr/share/zunoos/windows/7z2606-x64.exe').read_bytes();assert hashlib.sha256(exe).hexdigest()=='9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec'
pe=struct.unpack_from('<I',exe,60)[0];assert exe[pe:pe+6]==b'PE\0\0d\x86'
elf=(r/'usr/lib/wine/wine64').read_bytes();assert elf[:5]==b'\x7fELF\x02' and struct.unpack_from('<H',elf,18)[0]==62
header=(o/'filesystem-header.txt').read_text();n=lambda k:int(re.search(r'^'+k+r':\s+(\d+)',header,re.M)[1]);allocated=n('Block count')*n('Block size');occupied=(n('Block count')-n('Free blocks'))*n('Block size')
assert allocated<=3072*1048576 and occupied<=2300*1048576
unit=(r/'etc/systemd/system/zuno-windows-test.service').read_text()
for policy in ['User=zuno-windows','PrivateNetwork=yes','ProtectSystem=strict','ProtectHome=yes','NoNewPrivileges=yes','CapabilityBoundingSet=','PrivateDevices=yes','MemoryMax=512M']:assert policy in unit
j=dict(allocated_bytes=allocated,occupied_bytes=occupied,package_count=len(new),added_packages=added,removed_packages=[],changed_packages=[],locked_accounts=6,pristine_prefix=True,base_payload_matches=True,installer_sha256=hashlib.sha256(exe).hexdigest(),installer_bytes=len(exe),wine_version=(o/'wine-version.txt').read_text().strip(),native_wayland=True,xwayland=False,wine32=False)
(o/'image-audit.json').write_text(json.dumps(j,indent=2)+'\n');print(json.dumps(j))
PY
cleanup;trap - EXIT
[ "$(sha256sum "$out/rootfs.ext4")" = "$before" ]
printf 'M7_READ_ONLY_IMAGE_AUDIT_OK\n'
