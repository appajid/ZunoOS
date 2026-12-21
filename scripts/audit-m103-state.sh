#!/bin/sh
# Read-only inspection of a stopped QEMU workflow's merged regular-file image.
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd);disk="$repo/build/m10.3-release-$arch/audit.img"
[ -f "$disk" ];L=$(losetup --find --show --partscan --read-only "$disk");part=$L;[ "$arch" != amd64 ] || part=${L}p1
root=$(mktemp -d);cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L";rmdir "$root";};trap cleanup EXIT
e2fsck -fn "$part"
mount -o ro,noload "$part" "$root"
python3 - "$root" "$repo" "$arch" <<'PY'
import sys,json,hashlib,stat,shutil,subprocess
from pathlib import Path
root,repo,arch=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3];u=root/'var/lib/zuno-user'
assert (u/'search-folder/inside.txt').read_bytes()==b'Path test'
assert stat.S_IMODE((u/'search-folder').stat().st_mode)==0o700 and (u/'search-folder').stat().st_uid==996
assert stat.S_IMODE((u/'search-folder/inside.txt').stat().st_mode)==0o600 and (u/'search-folder/inside.txt').stat().st_uid==996
assert (u/'entry-042.txt').read_bytes()==b'Original seeded note\n'
assert not (u/'New folder').exists()
assert (u/'renamed.txt').read_bytes()==b'ZunoOS M10 persistence test'
assert not (u/'m10-note.txt').exists()
assert (u/'.appearance').read_bytes()==b'1'
assert (u/'.color-scheme').read_bytes()==b'1'
for pref in ['.appearance','.color-scheme']:
 st=(u/pref).lstat();assert stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode)==0o600 and st.st_uid==996
assert not list(u.glob('.zuno-pref-*'))
assert len(list((u/'.Trash').iterdir()))==0
assert len([p for p in u.iterdir() if not p.name.startswith('.')])==92
assert stat.S_IMODE(u.stat().st_mode)==0o700 and u.stat().st_uid==996
assert stat.S_IMODE((u/'renamed.txt').stat().st_mode)==0o600 and (u/'renamed.txt').stat().st_uid==996
packages=subprocess.check_output(['chroot',str(root),'dpkg-query','-W','-f=${binary:Package}\t${Version}\t${Architecture}\n'])
assert packages==(repo/f'build/desktop-diag7-rebuilt-20261114-{arch}/packages.tsv').read_bytes(),'package set changed'
(repo/f'evidence/m10.3/{arch}-packages.tsv').write_bytes(packages)
for helper in ['zuno-controls','zuno-wifi-recovery','zuno-keytrace']:
 assert (root/f'usr/lib/zunoos/{helper}').read_bytes()==(repo/f'build/m8-{arch}/{helper}').read_bytes(),'unchanged helper mismatch'
native=(repo/f'build/m10.3-{arch}/zuno-settings').read_bytes()
for name in ['usr/lib/zunoos/zuno-shell','usr/lib/zunoos/zuno-picker','usr/share/zuno/sample-bundle/zuno-settings']:assert (root/name).read_bytes()==native
logs=sorted((root/'var/log/zuno-hardware').glob('*-boot-*.log'));assert len(logs)==2,'expected exactly two fresh test boot logs'
out=repo/f'evidence/m10.3/{arch}-saved-bootlogs';out.mkdir(exist_ok=True)
for p in logs:
 assert 'M8_IDLE_SAMPLE=3' in p.read_text();shutil.copyfile(p,out/p.name)
r={'light_and_wallpaper_persisted':True,'private_preference_modes':True,'no_temporary_preference_files':True,'packages_unchanged':True,'baseline_helpers_unchanged':True,'filtered_target_preserved':True,'result':'verified','arch':arch,'saved_file_sha256':hashlib.sha256((u/'renamed.txt').read_bytes()).hexdigest(),'file_bytes':len((u/'renamed.txt').read_bytes()),'no_overwrite_verified':True,'trash_empty_after_undo':True,'file_and_appearance_survive_two_boots':True,'visible_entries':92,'native_image_binary_sha256':hashlib.sha256(native).hexdigest(),'boot_logs':len(logs),'physical_arm64':'pending'}
(repo/f'evidence/m10.3/{arch}-state-audit.json').write_text(json.dumps(r,indent=2)+'\n');print('M103_STATE_AUDIT_PASS',arch)
PY
