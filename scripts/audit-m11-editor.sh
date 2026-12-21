#!/bin/sh
set -eu
arch=$1;tag=${2:-editor};case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(pwd);image=build/m11-candidate-r6-$arch/$tag-audit.img
master=build/m11-candidate-r6-$arch/rootfs.ext4;[ "$arch" != amd64 ] || master=build/m11-candidate-r6-$arch/zunoos-m8-thinkpad-bios.img
M=$(losetup --find --show --partscan --read-only "$master");mp=$M;[ "$arch" != amd64 ] || mp=${M}p1;mr=$(mktemp -d);mount -o ro,noload "$mp" "$mr"
L=$(losetup --find --show --partscan --read-only "$image");p=$L;[ "$arch" != amd64 ] || p=${L}p1;r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r";umount "$mr";losetup -d "$M";rmdir "$mr"' EXIT
e2fsck -fn "$p";mount -o ro,noload "$p" "$r"
python3 - "$r" "$repo" "$arch" "$tag" "$mr" <<'PY'
from pathlib import Path
import sys,hashlib,json,stat,subprocess
r,repo=map(Path,sys.argv[1:3]);a,tag=sys.argv[3:5];master=Path(sys.argv[5]);state=r/'var/lib/zuno-notepad';work=state/'work'
expected='ZunoOS M11 Windows editor test\ncafé\nSaved by Notepad++'.encode()
assert (work/'saved-note.txt').read_bytes()==expected
assert (work/'seed.txt').read_bytes()=='ZunoOS M11 Windows editor test\ncafé\n'.encode()
assert not (state/'prefix').exists()
for p in [state,work]:assert p.stat().st_uid==985 and stat.S_IMODE(p.stat().st_mode)==0o700
for p in work.iterdir():assert p.is_file() and p.stat().st_uid==985 and stat.S_IMODE(p.stat().st_mode)==0o600
u=r/'var/lib/zuno-user';assert u.stat().st_uid==996 and stat.S_IMODE(u.stat().st_mode)==0o700
for i in range(90):
 p=u/f'entry-{i:03}.txt';assert p.read_bytes()==b'Original seeded note\n' and p.stat().st_uid==996 and stat.S_IMODE(p.stat().st_mode)==0o600
native=(repo/f'build/m11-native-bins-{a}/zuno-settings').read_bytes()
for p in ['usr/lib/zunoos/zuno-shell','usr/lib/zunoos/zuno-picker','usr/share/zuno/sample-bundle/zuno-settings','usr/lib/zunoos/settings/zuno-settings']:assert (r/p).read_bytes()==native
assert (r/'usr/lib/zunoos/settings/manifest').read_bytes()==(r/'usr/share/zuno/sample-bundle/manifest').read_bytes()
assert 'sha256='+hashlib.sha256(native).hexdigest() in (r/'usr/lib/zunoos/settings/manifest').read_text()
assert (r/'usr/lib/zunoos/zuno-controls').read_bytes()==(repo/f'build/m11-native-bins-{a}/zuno-controls').read_bytes()
assert (r/'usr/lib/zunoos/zuno-compat').read_bytes()==(repo/f'build/m11-r4-bin-{a}/zuno-compat').read_bytes()
row=next(x for x in json.loads((repo/'evidence/m11/app-inputs.json').read_text()) if x['arch']==a)
for n,h in row['files'].items():assert hashlib.sha256((r/'usr/share/zunoos/compat/notepad'/n).read_bytes()).hexdigest()==h
packages=subprocess.check_output(['chroot',str(r),'dpkg-query','-W','-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\n'])
assert packages==subprocess.check_output(['chroot',str(master),'dpkg-query','-W','-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\n'])
(repo/f'evidence/m11/{a}-{tag}-packages.tsv').write_bytes(packages)
logs=list((r/'var/log/zuno-hardware').glob('*-boot-*.log'));assert len(logs)==1
assert 'M8_IDLE_SAMPLE=3' in logs[0].read_text()
result={'arch':a,'test':tag,'result':'stopped-disk editor state verified','saved_bytes':len(expected),'saved_sha256':hashlib.sha256(expected).hexdigest(),'prefix_removed':True,'workspace_preserved':True,'private_modes':True,'all_90_native_seed_notes_unchanged':True,'native_payloads_and_manifests_match':True,'vendor_payloads_match':True,'boot_log_complete':True,'packages_match_new_master':True,'physical_arm64':'pending'}
(repo/f'evidence/m11/{a}-{tag}-state-audit.json').write_text(json.dumps(result,indent=2)+'\n');print('M11_EDITOR_STATE_AUDIT_PASS',a,tag)
PY
