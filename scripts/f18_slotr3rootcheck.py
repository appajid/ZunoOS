"""Inspect installed A and B on a separate, read-only guest view of the R3 retry disk."""
from core06_r3_index import *
from f18_desktop import hash_root
import base64

need(arch in arches and task.startswith('slotr3rootcheck-'),'inspection profile')
sig,cpin=authenticate_r3()
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
assets={a['path']:a['sha256'] for a in doc['artifacts']}
inv=r3/'inventory/source-inventory.json'
need(doc['candidate']==cid and sha(inv)==assets['inventory/source-inventory.json'],'inventory')
ref=read(inv)['architectures'][arch]
job=good('slotr3liveretry',arch)
v=read(job/'verified.json')
disk=scratch/job.name/arch/'ordinary-2.qcow2'
need(v['index']==ipin and v['cms']==cpin and v['arch']==arch and v['candidate']==cid and
     stable(disk)==v['disk'] and v['bundle']==assets[update(arch)] and v['rescue']==assets[media(arch)],'retry source')
work.mkdir()
roots={}
for slot,size in [('A',2**30),('B',ref['root_bytes'])]:
    roots[slot]=hash_root(disk,work,size,slot)
    need(roots[slot]==v['roots'][slot],'partition readback '+slot)
    print(arch,slot,'partition SHA-256 matched',roots[slot]['partition_sha256'])
need(roots['A']['partition_sha256']==ref['rescue']['slot_a_partition_sha256'] and
     roots['B']['prefix_sha256']==ref['root_sha256'],'published root references')
child=work/'inspect.qcow2'
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',disk,child],check=True)
cmd=r'''set -euo pipefail
export LC_ALL=C
trap 'echo FAILED_LINE_$LINENO' ERR
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
test "$(cat /sys/block/vdb/serial)" = r3-inspect
blockdev --setro /dev/vdb
test "$(blockdev --getro /dev/vdb)" = 1
modprobe squashfs
mkdir /run/view
for n in 4 5; do
 d=/dev/vdb$n
 blockdev --setro "$d"
 test "$(blockdev --getro "$d")" = 1
 test "$(blkid -s TYPE -o value "$d")" = squashfs
 echo ROOT_BEGIN_$n
 mount -t squashfs -o ro,nosuid,nodev,noexec "$d" /run/view
 findmnt -n -o SOURCE,FSTYPE,OPTIONS /run/view
 sha256sum /run/view/boot/zuno-initrd
 mkdir /run/ir$n
 unmkinitramfs /run/view/boot/zuno-initrd /run/ir$n
 cd /run/ir$n
 if test -e main/scripts/functions; then cd main; fi
 test -f scripts/functions
 sha256sum scripts/local scripts/functions
 grep -nE 'checkfs|FSTYPE|mountroot' scripts/local
 echo FUNCTIONS_BEGIN
 sed -n '/^_checkfs_once()/,/^}/p; /^checkfs()/,/^}/p' scripts/functions | base64
 echo FUNCTIONS_END
 find . -name 'fsck*' -print
 test -z "$(find . -name fsck.squashfs -print)"
 echo NO_SQUASHFS_HELPER_$n
 cd /
 umount /run/view
 echo ROOT_DONE_$n
done
echo INSPECT_COMPLETE
'''
log=out/'inspection.log'
t=assemble(cmd,[(child,'qcow2','r3-inspect')],log)
trace(log,['ROOT_BEGIN_4','NO_SQUASHFS_HELPER_4','ROOT_DONE_4','ROOT_BEGIN_5','NO_SQUASHFS_HELPER_5','ROOT_DONE_5','INSPECT_COMPLETE'])
need('FAILED_LINE_' not in t and 'SQUASHFS error' not in t and stable(disk)==v['disk'],'read-only inspection')
initrd=re.findall(r'(?m)^([a-f0-9]{64})  /run/view/boot/zuno-initrd$',t)
blocks=re.findall(r'FUNCTIONS_BEGIN\n(.*?)FUNCTIONS_END',t,re.S)
need(len(blocks)==2 and t.count('checkfs "${ROOT}" root "${FSTYPE}"')==2,'root call sites')
for slot,block in zip('AB',blocks):
    source=base64.b64decode(''.join(block.split()),validate=True).decode()
    need('fsck $spinner' in source and '-t "$TYPE" "$DEV"' in source,'checker dispatch')
    write(out/('checkfs-'+slot+'.txt'),source)
need(len(initrd)==2 and frozen_r3()==(frozen,pins),'inspected boot files')
write(out/'verified.json',dict(arch=arch,index=ipin,cms=cpin,candidate=cid,parent=job.name,roots=roots,
      inspection=sha(log),initrd=dict(zip('AB',initrd)),helper_present=False,physical_arm64='pending',release=False))
print('PASS',arch,'both installed roots inspected offline')
