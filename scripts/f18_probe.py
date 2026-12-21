from f18_trial import *
from f18_vm import assemble
inv,assets=inputs()
folder=scratch/task
folder.mkdir()
targets=[]
body="""set -euo pipefail
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
modprobe squashfs
mkdir /run/look
"""
for cpu,letter in zip(arches,'bc'):
    p=root/completed('picker',cpu).name/cpu/'first-update.qcow2'
    need(p.resolve()==p and not p.stat().st_mode&0o222,'original')
    child=folder/(cpu+'.qcow2')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',p,child],check=True)
    targets.append((child,'qcow2','check-'+cpu))
    body+=f"""
test "$(cat /sys/block/vd{letter}/serial)" = check-{cpu}
test "$(blkid -s PARTLABEL -o value /dev/vd{letter}5)" = ZUNO_ROOT_B
head -c {inv[cpu]['root_bytes']} /dev/vd{letter}5 | sha256sum | grep {inv[cpu]['root_sha256']}
mount -o ro -t squashfs /dev/vd{letter}5 /run/look
cd /run/look
echo PROBE_{cpu}
cat etc/systemd/system/zuno-update-health.service usr/lib/systemd/system/rauc.service
ls -l etc/systemd/system/*rauc* || :
sha256sum etc/systemd/system/zuno-update-health.service usr/lib/zunoos/zuno-update
grep -ahEo 'systemd\\.(unit-dropin|extra-unit|set_credential_binary)[a-zA-Z._-]*' usr/lib/systemd/systemd usr/lib/systemd/system-generators/* usr/lib/*/systemd/libsystemd-core* 2>/dev/null | sort -u || :
cd /
umount /run/look
"""
text=assemble(body,targets,out/'probe.log')
need(text.count('PROBE_')==2,'incomplete inspection')
write(out/'verified.json',dict(hash=sha(out/'probe.log'),roots={k:inv[k]['root_sha256'] for k in arches}))
