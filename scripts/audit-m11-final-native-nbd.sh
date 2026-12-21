#!/bin/sh
set -eu
arch=$1;tag=${2:-editor};case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(pwd);image=build/m11-candidate-r6-$arch/$tag-audit.img
profile=${PROFILE:-m11-candidate-r6-$arch}
master=build/$profile/rootfs.ext4;[ "$arch" != amd64 ] || master=build/$profile/zunoos-m8-thinkpad-bios.img
M=;mr=;root=;connected=0
cleanup(){
 if [ -n "$root" ];then mountpoint -q "$root" && umount "$root" || :;rmdir "$root";fi
 if [ "$connected" = 1 ];then qemu-nbd --disconnect /dev/nbd0;fi
 if [ -n "$mr" ];then mountpoint -q "$mr" && umount "$mr" || :;rmdir "$mr";fi
 [ -z "$M" ] || losetup -d "$M"
}
trap cleanup EXIT
M=$(losetup --find --show --partscan --read-only "$master");mp=$M;[ "$arch" != amd64 ] || mp=${M}p1;mr=$(mktemp -d);mount -o ro,noload "$mp" "$mr"
modprobe nbd nbds_max=4 max_part=16
[ ! -e /sys/block/nbd0/pid ]
source=build/$profile/${SOURCE:-$arch-workflow}.qcow2
qemu-nbd --read-only --format=qcow2 --connect=/dev/nbd0 "$source";connected=1
expected=$(stat -c %s "$master")
for i in $(seq 1 100);do [ "$(blockdev --getsize64 /dev/nbd0)" != "$expected" ] || break;sleep .1;done
[ "$(blockdev --getsize64 /dev/nbd0)" = "$expected" ]
blockdev --getro /dev/nbd0 | grep -qx 1
p=/dev/nbd0;[ "$arch" != amd64 ] || p=/dev/nbd0p1
for i in $(seq 1 100);do [ ! -b "$p" ] || break;sleep .1;done
[ -b "$p" ];root=$(mktemp -d)
e2fsck -fn "$p";mount -o ro,noload "$p" "$root"
python3 - "$root" "$repo" "$arch" "$mr" "$profile" <<'PY'
import sys,json,hashlib,stat,shutil,subprocess
from pathlib import Path
root,repo,arch=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3];master=Path(sys.argv[4]);profile=sys.argv[5];u=root/'var/lib/zuno-user'
assert (u/'search-folder/inside.txt').read_bytes()==b'Path test'
assert stat.S_IMODE((u/'search-folder').stat().st_mode)==0o700 and (u/'search-folder').stat().st_uid==996
assert stat.S_IMODE((u/'search-folder/inside.txt').stat().st_mode)==0o600 and (u/'search-folder/inside.txt').stat().st_uid==996
for i in range(90):
 f=u/f'entry-{i:03}.txt';assert f.read_bytes()==b'Original seeded note\n'
 st=f.stat();assert stat.S_IMODE(st.st_mode)==0o600 and st.st_uid==996
assert not (u/'New folder').exists()
assert (u/'recovered-note.txt').read_bytes()==b'Trash recovery test'
st=(u/'recovered-note.txt').stat();assert stat.S_IMODE(st.st_mode)==0o600 and st.st_uid==996
assert not (u/'recover-later.txt').exists()
assert (u/'renamed.txt').read_bytes()==b'ZunoOS M10 persistence test'
assert not (u/'m10-note.txt').exists()
assert (u/'.appearance').read_bytes()==b'1'
assert (u/'.color-scheme').read_bytes()==b'1'
for pref in ['.appearance','.color-scheme']:
 st=(u/pref).lstat();assert stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode)==0o600 and st.st_uid==996
assert not list(u.glob('.zuno-pref-*'))
assert (u/'.recent-files').read_bytes()==b'ZREC1\x00'
st=(u/'.recent-files').lstat();assert stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode)==0o600 and st.st_uid==996
assert len(list((u/'.Trash').iterdir()))==0
assert len([p for p in u.iterdir() if not p.name.startswith('.')])==93
assert stat.S_IMODE(u.stat().st_mode)==0o700 and u.stat().st_uid==996
assert stat.S_IMODE((u/'renamed.txt').stat().st_mode)==0o600 and (u/'renamed.txt').stat().st_uid==996
packages=subprocess.check_output(['chroot',str(root),'dpkg-query','-W','-f=${binary:Package}\t${Version}\t${Architecture}\n'])
assert packages==subprocess.check_output(['chroot',str(master),'dpkg-query','-W','-f=${binary:Package}\t${Version}\t${Architecture}\n']),'package set changed'
(repo/f'evidence/m11/final-native-regression/{arch}-packages.tsv').write_bytes(packages)
for helper in ['zuno-wifi-recovery','zuno-keytrace']:
 assert (root/f'usr/lib/zunoos/{helper}').read_bytes()==(repo/f'build/m8-{arch}/{helper}').read_bytes(),'unchanged helper mismatch'
assert (root/'usr/lib/zunoos/wayland-access').read_bytes()==(repo/'scripts/wayland-access-m104.sh').read_bytes()
assert (root/'etc/systemd/system/zuno-session.service.d/m104-startup.conf').read_text()=='[Service]\nTimeoutStartSec=150\n'
assert (root/'usr/lib/zunoos/zuno-controls').read_bytes()==(repo/('build/m11-final-bin-arm64/zuno-controls' if arch=='arm64' and profile=='m11-final-arm64' else f'build/m11-native-bins-{arch}/zuno-controls')).read_bytes()
native=(repo/f'build/m11-native-bins-{arch}/zuno-settings').read_bytes()
for name in ['usr/lib/zunoos/zuno-shell','usr/lib/zunoos/zuno-picker','usr/share/zuno/sample-bundle/zuno-settings']:assert (root/name).read_bytes()==native
assert (root/'etc/systemd/system/zuno-hardware-menu.service').is_symlink() and (root/'etc/systemd/system/zuno-hardware-menu.service').readlink()==Path('/dev/null')
assert not (root/'etc/systemd/system/multi-user.target.wants/zuno-hardware-menu.service').exists()
assert (root/'etc/zunoos/session-bus.conf').read_bytes()==(repo/'evidence/m10-closure/frozen-config/session-bus.conf').read_bytes()
assert (root/'etc/pam.d/zuno-unlock').read_bytes()==(repo/'config/desktop/pam-unlock').read_bytes()
assert (root/'usr/lib/zunoos/zuno-unlock').read_bytes()==(repo/f'build/m10.10-final-{arch}/zuno-unlock').read_bytes()
modules=list((root/'usr/lib').glob('**/weston/desktop-shell.so'));assert len(modules)==1 and modules[0].read_bytes()==(repo/f'build/m10.10-final-{arch}/desktop-shell.so').read_bytes()
for binary in ['libzuno-accessibility.so','zuno-accessibility-broker']:
 assert (root/'usr/lib/zunoos'/binary).read_bytes()==(repo/f'build/m10.10-final-{arch}'/binary).read_bytes()
assert (root/'usr/bin/zuno-app-runtime').read_bytes()==(repo/f'build/m10.10-final-{arch}/zuno-app-runtime').read_bytes()
assert (root/'usr/lib/zunoos/settings/zuno-settings').read_bytes()==native
assert (root/'usr/lib/zunoos/settings/manifest').read_bytes()==(root/'usr/share/zuno/sample-bundle/manifest').read_bytes()
assert 'sha256='+hashlib.sha256(native).hexdigest() in (root/'usr/lib/zunoos/settings/manifest').read_text()
for name in ['accessibility-bus.conf','session-bus.conf']:
 assert (root/'etc/zunoos'/name).read_bytes()==(repo/'evidence/m10-closure/frozen-config'/name).read_bytes()
shadow=(root/'etc/shadow').read_text().splitlines();assert any(x.startswith('root:!') or x.startswith('root:*') for x in shadow)
assert any(x.startswith('zuno:$') for x in shadow),'synthetic fixture password missing'
logs=sorted((root/'var/log/zuno-hardware').glob('*-boot-*.log'));assert len(logs)==3,'expected exactly three fresh test boot logs'
out=repo/f'evidence/m11/final-native-regression/{arch}-saved-bootlogs';out.mkdir(exist_ok=True)
for p in logs:
 assert 'M8_IDLE_SAMPLE=3' in p.read_text();shutil.copyfile(p,out/p.name)
r={'cross_boot_trash_recovery':True,'trash_collision_preserved_existing_note':True,'recovered_file_sha256':hashlib.sha256((u/'recovered-note.txt').read_bytes()).hexdigest(),'recovered_file_bytes':19,'all_90_seed_documents_unchanged':True,'recent_clear_persisted_without_document_loss':True,'history_private':True,'light_and_wallpaper_persisted':True,'private_preference_modes':True,'no_temporary_preference_files':True,'packages_match_final_inventory':True,'unchanged_wifi_and_keytrace_helpers':True,'controls_match_m11':True,'filtered_target_preserved':True,'result':'verified','arch':arch,'saved_file_sha256':hashlib.sha256((u/'renamed.txt').read_bytes()).hexdigest(),'file_bytes':len((u/'renamed.txt').read_bytes()),'no_overwrite_verified':True,'trash_empty_after_undo':True,'file_and_appearance_survive_two_boots':True,'visible_entries':93,'native_image_binary_sha256':hashlib.sha256(native).hexdigest(),'boot_logs':len(logs),'physical_arm64':'pending'}
(repo/f'evidence/m11/final-native-regression/{arch}-state-audit.json').write_text(json.dumps(r,indent=2)+'\n');print('M110_STATE_AUDIT_PASS',arch)
PY
