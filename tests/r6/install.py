import sys;from lab import *
a=sys.argv[1];sha=hashlib.file_digest(open(W/f'template-{a}.img','rb'),'sha256').hexdigest()
work=W/f'work-{a}.ext4';subprocess.run(f'truncate -s 12G {work}; mkfs.ext4 -q -F {work}; mkdir -p mw-{a}; mount -o loop {work} mw-{a}; cp --sparse=always template-{a}.img mw-{a}/template.img; cp tools/{a}/zuno-install mw-{a}/; umount mw-{a}',shell=True,check=True,cwd=W)
cp=W/f'o/{a}.kernel';cp.write_bytes(open(W/f'root/{a}/boot/zuno-vmlinuz','rb').read())
g=G(a,f'install-{a}',[(W/f'rel/{a}/1.3.20.sqfs','raw',True),(work,'raw',False)],kernel=(cp,W/f'o/{a}.initrd',f'root=/dev/vda ro rootfstype=squashfs console={CON[a]} loglevel=4 panic=3 init=/bin/bash'),ga=False,mem=2048)
g.wait('(none):',300);g.sh("stty -echo cols 200; export PATH=/usr/sbin:/usr/bin:/sbin:/bin PS1=")
print(g.sh('mount -t proc proc /proc; mount -t sysfs sys /sys; mount -t tmpfs tmpfs /run; mount -t tmpfs tmpfs /tmp; mkdir -p /run/o/u /run/o/w /run/work; mount -t overlay o -o lowerdir=/etc,upperdir=/run/o/u,workdir=/run/o/w /etc; mount -t ext4 /dev/vdb /run/work && /usr/lib/systemd/systemd-udevd --daemon; udevadm trigger; udevadm settle; mkdir -p /etc/zunoos')[1][-500:])
g.sh(f"printf '{a} {sha}\\n' > /etc/zunoos/install-source.pin; printf '{DISK}' > /tmp/1; printf '{REC}' > /tmp/2; printf '{PW}' > /tmp/3")
t=time.time();rc,o=g.sh(f'/run/work/zuno-install install /run/work/template.img /run/work/installed.img {a} {sha} --erase-new-virtual-disk --desktop-storage 3</tmp/1 4</tmp/2 5</tmp/3',1800)
print(rc,o[-1200:],round(time.time()-t));g.sh('sync; umount /run/work');g.kill()
assert rc==0
subprocess.run(f'mount -o loop,ro {work} mw-{a}; qemu-img convert -O qcow2 -f raw mw-{a}/installed.img base-{a}.qcow2; umount mw-{a}; ls -la base-{a}.qcow2',shell=True,check=True,cwd=W)
