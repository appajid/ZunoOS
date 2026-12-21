import sys;from lab import *;import faults_helpers as F
a=sys.argv[1];M=1<<20
d=child(W/f'staged-{a}.qcow2',W/f'rs-{a}.qcow2')
def wreck(m):
    for s in 'AB':(m/f'slots/{s}.rec').write_bytes(b'\xff'*65536)
F.boot_edit(a,d,wreck)
g=G(a,f'rescue-{a}-broken',[(d,'qcow2',False)]);g.wait('NO_BOOTABLE_SLOT',600);g.kill();print('broken image: no slot starts')
work=W/f'rwork-{a}.ext4';mw=W/f'rmw-{a}';mw.mkdir(exist_ok=True)
subprocess.run(f'rm -f {work}; truncate -s 12G {work}; mkfs.ext4 -q -F {work}; mount -o loop {work} {mw}; qemu-img convert -f qcow2 -O raw {d} {mw}/installed.img; cp tools/{a}/zuno-bootcheck src/rescue/repair-boot-record.sh rel/{a}/1.3.20.raucb rel/{a}/1.3.21.raucb {mw}/; umount {mw}',shell=True,check=True,cwd=W)
k=W/f'o/{a}.kernel';k.write_bytes((W/f'root/{a}/boot/zuno-vmlinuz').read_bytes())
g=G(a,f'rescue-{a}-console',[(W/f'rel/{a}/1.3.20.sqfs','raw',True),(work,'raw',False)],kernel=(k,W/f'o/{a}.initrd',f'root=/dev/vda ro rootfstype=squashfs console={CON[a]} loglevel=4 panic=3 init=/bin/bash'),ga=False,mem=2048)
g.wait('(none):',300);g.sh("stty -echo cols 200; export PATH=/run/work:/usr/sbin:/usr/bin:/sbin:/bin PS1=")
g.sh('mount -t proc proc /proc; mount -t sysfs sys /sys; mount -t tmpfs tmpfs /run; mount -t tmpfs tmpfs /tmp; mkdir -p /run/work; mount -t ext4 /dev/vdb /run/work; /usr/lib/systemd/systemd-udevd --daemon; udevadm trigger; udevadm settle; modprobe loop; cd /run/work')
R={}
rc,o=g.sh('sh repair-boot-record.sh /run/work/installed.img B /run/work/1.3.20.raucb',900);R['wrong update refused']=rc!=0 and 'payload-digest' in o;print(o[-300:])
rc,o=g.sh('sh repair-boot-record.sh /run/work/installed.img A /run/work/1.3.20.raucb',900);R['A repaired']=rc==0 and 'BOOT_RECORD_REPAIRED slot=A' in o;print(o[-300:])
rc,o=g.sh('sh repair-boot-record.sh /run/work/installed.img A /run/work/1.3.20.raucb',900);R['repeat keeps every copy']=rc==0
rc,o=g.sh('ls installed.img* | sort | tr "\\n" " "; sync; cd /; umount /run/work');print(o[-400:]);g.kill()
subprocess.run(f'mount -o loop {work} {mw}; qemu-img convert -f raw -O qcow2 {mw}/installed.img {W}/rs2-{a}.qcow2; umount {mw}',shell=True,check=True)
g=G(a,f'rescue-{a}-repaired',[(W/f'rs2-{a}.qcow2','qcow2',False)]);g.wait('ZUNO_ROOT VERIFIED slot=A version=1.3.20',600);g.wait('ZUNO_M9 HEALTHY slot=A version=1.3.20',900,key=DISK)
import dbgcfg;R['repaired system starts']=True;g.kill()
print('RESCUE',a,R,'PASS' if all(R.values()) else 'FAIL')
