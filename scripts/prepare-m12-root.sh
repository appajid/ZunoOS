#!/bin/sh
set -eu
arch=$1;out=build/m12-stage-$arch
L=$(losetup --find --show --partscan "$out/stage.img");p=$L;[ "$arch" != amd64 ]||p=${L}p1
source=build/m11-final-arm64/rootfs.ext4;[ "$arch" != amd64 ]||source=build/m11-quiet-amd64/zunoos-m8-thinkpad-bios.img
S=$(losetup --find --show --read-only --partscan "$source");sp=$S;[ "$arch" != amd64 ]||sp=${S}p1
r=$(mktemp -d);s=$(mktemp -d)
cleanup(){ for x in "$r/dev" "$r/proc" "$r/sys" "$r" "$s";do mountpoint -q "$x"&&umount "$x"||:;done;losetup -d "$L" "$S";rmdir "$r" "$s";};trap cleanup EXIT
mount "$p" "$r";mount -o ro,noload "$sp" "$s"
mount --bind /dev "$r/dev";mount -t proc proc "$r/proc";mount --bind /sys "$r/sys"
python3 - "$r" "$s" <<'PY'
from pathlib import Path
import sys,subprocess,shutil,json
r,s=map(Path,sys.argv[1:]);kernel=next((r/'lib/modules').iterdir()).name;copied=[]
for n in ['dm_crypt','xts','aes_generic','cbc','sha256_generic','af_alg','algif_skcipher']:
 p=subprocess.run(['chroot',str(s),'modprobe','--show-depends','--set-version',kernel,n],capture_output=True,text=True)
 if p.returncode and n in ['dm_crypt','xts']:raise RuntimeError(p.stderr)
 for line in p.stdout.splitlines():
  if line.startswith('insmod '):
   rel=line.split()[1].lstrip('/');d=r/rel;d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(s/rel,d);copied.append(rel)
Path('evidence/m12/'+('arm64' if kernel.endswith('arm64') else 'amd64')+'-crypto-modules.json').write_text(json.dumps(sorted(set(copied)),indent=2)+'\n')
subprocess.run(['chroot',str(r),'depmod','-a',kernel],check=True)
PY
install -m755 config/installer/initramfs-hook "$r/etc/initramfs-tools/hooks/zuno-m12"
install -m755 config/installer/initramfs-bottom "$r/etc/initramfs-tools/scripts/init-bottom/zuno-m12"
# This curated native-only profile retains the verified signed update mechanism.
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/lib/zunoos/settings/zuno-settings usr/share/zuno/sample-bundle/zuno-settings;do rm -f "$r/$f";install -m755 "build/m11-native-bins-$arch/zuno-settings" "$r/$f";done
control=build/m11-native-bins-amd64/zuno-controls;[ "$arch" != arm64 ]||control=build/m11-final-bin-arm64/zuno-controls
install -m755 "$control" "$r/usr/lib/zunoos/zuno-controls"
hash=$(sha256sum "$r/usr/lib/zunoos/zuno-shell"|cut -d' ' -f1)
for manifest in "$r/usr/lib/zunoos/settings/manifest" "$r/usr/share/zuno/sample-bundle/manifest";do sed -i "s/^sha256=.*/sha256=$hash/" "$manifest";done
sed -i 's/Type=oneshot/Type=simple/;s/TimeoutStartSec=360/TimeoutStartSec=10/' "$r/etc/systemd/system/zuno-m9-test.service"
install -m755 tests/m12/agent.sh "$r/usr/lib/zunoos/m9-test-agent"
# Test agent remains fixture-only, not an installer/idle daemon.
: > "$r/etc/machine-id"
cp "$r/etc/shadow" "$out/initial-shadow";cp "$r/etc/passwd" "$out/initial-passwd"
sed -i 's/^root:[^:]*/root:!/;s/^zuno:[^:]*/zuno:!/' "$out/initial-shadow"
cp "$out/initial-shadow" "$r/etc/shadow"
sed -i 's@LABEL=ZUNOSTATE /state@/dev/mapper/zuno-state /state@' "$r/etc/fstab"
# Already mounted before PID1; explicitly preserve bindings across systemd reloads.
sed -i '\@^/state/identity/@d' "$r/etc/fstab"
printf '\n/state/identity/machine-id /etc/machine-id none bind 0 0\n/state/identity/shadow /etc/shadow none bind 0 0\n' >> "$r/etc/fstab"
chroot "$r" update-initramfs -u -k all
rm "$r/boot/zuno-initrd";initrd=$(find "$r/boot" -maxdepth 1 -name 'initrd.img-*'|head -1);ln "$initrd" "$r/boot/zuno-initrd"
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Installed-Size}\n' > "$out/packages.tsv"
[ ! -e "$r/usr/lib/zunoos/zuno-compat" ]
sync -f "$r";cleanup;trap - EXIT
