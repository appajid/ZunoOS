#!/bin/sh
set -eu
trap 'r=$?;stty echo||:;echo C2_MATRIX_EXIT=$r' EXIT
umask 077
arch=$(cat /etc/zunoos/rescue-arch);pin=$(cut -d' ' -f2 /etc/zunoos/install-source.pin)
findmnt -n -o FSTYPE /work | grep '^ext4$'
echo C2_RESOURCE_SAMPLE;grep -E '^(MemTotal|MemAvailable|MemFree|Cached):' /proc/meminfo;cat /proc/uptime
mkdir /run/fat;mount /dev/vdc /run/fat
for location in /run/fat /tmp;do
 set +e
 script -q -e -c "zuno-provision /payload/install-template.img $location/refused.img $arch $pin --create-new-image" /run/front-refusal >/run/front-driver 2>&1;a=$?
 zuno-install install /payload/install-template.img "$location/refused.img" "$arch" "$pin" --erase-new-virtual-disk > /run/back-refusal 2>&1;b=$?
 set -e
 test "$a" = 2;test "$b" != 0;grep -i 'unsupported.*filesystem' /run/front-refusal;grep -i 'unsupported.*filesystem' /run/back-refusal
 test ! -e "$location/refused.img";test ! -e "$location/refused.img.partial";! grep 'Disk unlock:' /run/front-refusal
 echo "C2_FILESYSTEM_REFUSAL_PASS $location frontend=$a backend=$b before_credentials=1"
done
umount /run/fat
echo C2_FRESH_INSTALL_BEGIN
zuno-provision /payload/install-template.img /work/installed.img "$arch" "$pin" --create-new-image
echo C2_FRESH_INSTALL_COMPLETE
# C3: preserve schema-1 state on /work, simulate both damaged cases, and
# restore it only from this independently booted rescue environment.
loop=$(losetup --find --show --partscan /work/installed.img)
mkdir /run/c3-boot-state
mount "${loop}p3" /run/c3-boot-state
envfile=/run/c3-boot-state/grub/grubenv
cp "$envfile" /work/c3-grubenv.schema1
chmod 600 /work/c3-grubenv.schema1
backup_sha=$(sha256sum /work/c3-grubenv.schema1 | cut -d' ' -f1)
initial=$(grub-editenv "$envfile" list)
printf '%s\n' "$initial" | grep -E '^A_OK=1$'
printf '%s\n' "$initial" | grep -E '^A_TRY=0$'
echo C3_RESCUE_SCHEMA1_BACKUP_VERIFIED
rm "$envfile"
test ! -e "$envfile"
echo C3_MISSING_BOOT_STATE_OBSERVED
cp /work/c3-grubenv.schema1 "$envfile"; chmod 600 "$envfile"
test "$(sha256sum "$envfile" | cut -d' ' -f1)" = "$backup_sha"
restored=$(grub-editenv "$envfile" list)
printf '%s\n' "$restored" | grep -E '^A_OK=1$'
printf '%s\n' "$restored" | grep -E '^A_TRY=0$'
echo C3_MISSING_BOOT_STATE_RESTORED_IN_RESCUE
printf 'not a grub environment\n' > "$envfile"
if grub-editenv "$envfile" list >/run/c3-invalid-state 2>&1; then echo C3_INVALID_STATE_UNEXPECTEDLY_ACCEPTED; exit 31; fi
echo C3_INVALID_BOOT_STATE_OBSERVED
cp /work/c3-grubenv.schema1 "$envfile"; chmod 600 "$envfile"
test "$(sha256sum "$envfile" | cut -d' ' -f1)" = "$backup_sha"
restored=$(grub-editenv "$envfile" list)
printf '%s\n' "$restored" | grep -E '^A_OK=1$'
printf '%s\n' "$restored" | grep -E '^A_TRY=0$'
echo C3_INVALID_BOOT_STATE_RESTORED_IN_RESCUE
sync -f /run/c3-boot-state
umount /run/c3-boot-state
losetup -d "$loop"
zuno-rescue bind /work/installed.img /work/installed.luks-header /work/installed.binding
binding=$(sha256sum /work/installed.binding|cut -d' ' -f1);cat /work/installed.binding
echo C2_BINDING_END
stty -echo;printf 'C2 seed disk unlock: ';IFS= read -r credential;stty echo;echo
loop=$(losetup --find --show --partscan /work/installed.img)
printf '%s' "$credential"|cryptsetup open --key-file - "${loop}p6" c2-seed;unset credential
dmsetup mknodes c2-seed
mkdir /run/state;mount /dev/mapper/c2-seed /run/state
printf 'C2 saved safely!' >/run/state/zuno-user/c2-persistence.txt;chown 996:988 /run/state/zuno-user/c2-persistence.txt;chmod 600 /run/state/zuno-user/c2-persistence.txt
(cd /run/state;sha256sum identity/machine-id identity/shadow zuno-user/c2-persistence.txt) >/work/baseline.txt
sync -f /run/state;umount /run/state;cryptsetup close c2-seed;losetup -d "$loop"
# Test-only export to two explicitly attached blank virtual disks. This is not
# a supported physical installation path; the actual install is a regular file.
test "$(blockdev --getsize64 /dev/vdd)" = 2889875456
test "$(blockdev --getsize64 /dev/vde)" = 2889875456
for dev in /dev/vdd /dev/vde;do
 test "$(dd if="$dev" bs=1M count=1 status=none|sha256sum|cut -d' ' -f1)" = 30e14955ebf1352266dc2ff8067e68104607e750abb9d3b36582b8af909fcb58
 done
dd if=/work/installed.img of=/dev/vdd bs=4M conv=fsync status=none
echo C2_FRESH_EXPORT_COMPLETE
cp --sparse=always /work/installed.img /work/damaged.img
state=$(sed -n 's/^state_offset=//p' /work/installed.binding);header=$(sed -n 's/^backup_bytes=//p' /work/installed.binding)
test $((state%1048576)) = 0;test $((header%1048576)) = 0
dd if=/dev/zero of=/work/damaged.img bs=1M seek=$((state/1048576)) count=$((header/1048576)) conv=notrunc,fsync status=none
loop=$(losetup --find --show --partscan --read-only /work/damaged.img)
set +e;cryptsetup luksUUID "${loop}p6" >/run/damaged-check 2>&1;r=$?;set -e;test "$r" != 0;losetup -d "$loop"
source_before=$(sha256sum /work/damaged.img|cut -d' ' -f1)
# A valid but unrelated LUKS2 header, with an ephemeral random test key.
truncate -s 64M /work/foreign-volume.img;dd if=/dev/urandom of=/run/foreign-key bs=32 count=1 status=none
cryptsetup luksFormat --type luks2 --batch-mode --pbkdf pbkdf2 --iter-time 10 --key-file /run/foreign-key /work/foreign-volume.img
cryptsetup luksHeaderBackup /work/foreign-volume.img --header-backup-file /work/foreign-header;rm /run/foreign-key
cp /work/installed.luks-header /work/tampered-header
printf X | dd of=/work/tampered-header bs=1 seek=4096 conv=notrunc status=none
cp /work/installed.binding /work/incompatible.binding;sed 's/^format=.*/format=ZUNO_RECOVERY_BINDING_V999/' /work/installed.binding > /work/incompatible.binding
other=amd64;test "$arch" != amd64||other=arm64;sed "s/^arch=.*/arch=$other/" /work/installed.binding >/work/wrong-arch.binding
sed 's/^luks_uuid=.*/luks_uuid=00000000-0000-0000-0000-000000000000/' /work/installed.binding >/work/wrong-uuid.binding
sed 's/^state_guid=.*/state_guid=00000000000000000000000000000000/' /work/installed.binding >/work/wrong-geometry.binding
for name in foreign tampered incompatible wrong-arch wrong-pin wrong-uuid wrong-geometry;do
 backup=/work/installed.luks-header;record=/work/installed.binding;expected=$binding
 case "$name" in
 foreign) backup=/work/foreign-header;;
 tampered) backup=/work/tampered-header;;
 incompatible) record=/work/incompatible.binding;expected=$(sha256sum "$record"|cut -d' ' -f1);;
 wrong-arch) record=/work/wrong-arch.binding;expected=$(sha256sum "$record"|cut -d' ' -f1);;
 wrong-uuid|wrong-geometry) record=/work/$name.binding;expected=$(sha256sum "$record"|cut -d' ' -f1);;
 wrong-pin) expected=0000000000000000000000000000000000000000000000000000000000000000;;
 esac
 set +e;zuno-rescue restore /work/damaged.img "/work/refused-$name.img" "$backup" "$record" "$expected" --restore-new-copy >/run/refusal 2>&1;r=$?;set -e
 test "$r" = 2;grep 'ZUNO_RESCUE REFUSED' /run/refusal;test ! -e "/work/refused-$name.img";test ! -e "/work/refused-$name.img.partial"
 echo "C2_RECOVERY_REFUSAL_PASS $name before_output=1"
done
printf 'preserve-existing' >/work/existing.img
set +e;zuno-rescue restore /work/damaged.img /work/existing.img /work/installed.luks-header /work/installed.binding "$binding" --restore-new-copy >/run/existing-refusal 2>&1;r=$?;set -e
test "$r" = 2;test "$(cat /work/existing.img)" = preserve-existing;test ! -e /work/existing.img.partial
echo C2_EXISTING_REFUSAL_PASS
ln -s /work/installed.img /work/symlink.img
for dest in /work/symlink.img /dev/vdd;do
 set +e;zuno-rescue restore /work/damaged.img "$dest" /work/installed.luks-header /work/installed.binding "$binding" --restore-new-copy >/run/target-refusal 2>&1;r=$?;set -e
 test "$r" = 2;grep 'existing output refused' /run/target-refusal
 echo "C2_TARGET_REFUSAL_PASS $dest"
done
mount /dev/vdc /run/fat
set +e;zuno-rescue restore /work/damaged.img /run/fat/refused-recovery.img /work/installed.luks-header /work/installed.binding "$binding" --restore-new-copy >/run/fs-refusal 2>&1;r=$?;set -e
test "$r" = 2;grep 'unsupported destination filesystem' /run/fs-refusal;test ! -e /run/fat/refused-recovery.img;umount /run/fat
echo C2_RESCUE_FILESYSTEM_REFUSAL_PASS
truncate -s 64M /work/smallfs.img;mkfs.ext4 -q -F -m0 /work/smallfs.img
small=$(losetup --find --show /work/smallfs.img);mkdir /run/small;mount "$small" /run/small
set +e;zuno-rescue restore /work/damaged.img /run/small/refused.img /work/installed.luks-header /work/installed.binding "$binding" --restore-new-copy >/run/space-refusal 2>&1;r=$?;set -e
test "$r" = 2;grep 'insufficient destination space' /run/space-refusal;test ! -e /run/small/refused.img;test ! -e /run/small/refused.img.partial
umount /run/small;losetup -d "$small";echo C2_RESCUE_SPACE_REFUSAL_PASS
source_after=$(sha256sum /work/damaged.img|cut -d' ' -f1);test "$source_before" = "$source_after";echo "C2_REFUSALS_SOURCE_UNCHANGED sha256=$source_after"
echo C2_RECOVERY_BEGIN
zuno-rescue restore /work/damaged.img /work/recovered.img /work/installed.luks-header /work/installed.binding "$binding" --restore-new-copy
test "$(sha256sum /work/damaged.img|cut -d' ' -f1)" = "$source_before"
echo C2_RECOVERY_COMPLETE
stty -echo;printf 'C2 recovery unlock: ';IFS= read -r credential;stty echo;echo
loop=$(losetup --find --show --partscan /work/recovered.img)
printf '%s' "$credential"|cryptsetup open --readonly --key-file - "${loop}p6" c2-check;unset credential
dmsetup mknodes c2-check
e2fsck -fn /dev/mapper/c2-check
mount -o ro,noload /dev/mapper/c2-check /run/state
(cd /run/state;sha256sum -c /work/baseline.txt)
test "$(cat /run/state/zuno-user/c2-persistence.txt)" = 'C2 saved safely!'
test "$(stat -c '%a:%u:%g' /run/state/zuno-user/c2-persistence.txt)" = 600:996:988
cat /work/baseline.txt;echo C2_ACCOUNT_FILE_STATE_PRESERVED
umount /run/state;cryptsetup close c2-check;losetup -d "$loop"
# Select a verified but unconfirmed ordinary B trial on the recovered copy.
# This occurs AFTER the header-only restore/non-header audit; it is an explicit
# boot selection, not an assertion that restoration changed no later bytes.
loop=$(losetup --find --show --partscan /work/recovered.img);mkdir /run/boot-select;mount "${loop}p3" /run/boot-select
grub-editenv /run/boot-select/grub/grubenv set 'ORDER=B A' B_OK=1 B_TRY=0
sync -f /run/boot-select;umount /run/boot-select;losetup -d "$loop"
echo C2_RECOVERED_B_TRIAL_SELECTED
 dd if=/work/recovered.img of=/dev/vde bs=4M conv=fsync status=none
echo C2_RECOVERED_EXPORT_COMPLETE
sync;test -z "$(losetup -a)";umount /work
echo C2_INDEPENDENT_MATRIX_PASS
poweroff -f
