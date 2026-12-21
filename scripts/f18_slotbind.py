"""Inspect failed recovery binding on a new Seagate child. No production keys."""
from core06_files import *
p,inv,assets=frozen()
failed=other/('slotblank-'+arch+'-1')
bad=failed/arch/'install.log'
need(read(failed/'serial.json')['status']!=0 and 'cryptsetup refused' in bad.read_text() and 'FULL_EXPORT_MATCH' not in bad.read_text(),'failure scope')
disk=scratch/failed.name/arch/'workspace.qcow2'
initial=stamp(disk)
vm=salvage['vm']
work.mkdir()
child=work/'diagnostic.qcow2'
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',disk,child],check=True)
rescue=release/media(arch)
s=verified_asset(arch,media,assets)
log=out/'recheck.log'
with tempfile.TemporaryDirectory(dir=work) as tmp:
    g=vm['Guest'](arch,rescue,log,Path(tmp),vm['disk_args'](child,'qcow2','test-child'),readonly=True,image_format='raw',prioritize_os_disk=True)
    try:
        vm['prompt'](g)
        check=vm['check']
        check(g,'test "$(cat /sys/block/vdb/serial)" = test-child; test "$(findmnt -n -o SOURCE /work)" = /dev/vdb; cd /work; test ! -e installed.binding; test -f installed.luks-header; test -f installed.img; stat -c "%s %a" installed.img installed.luks-header; mkdir /work/probes')
        check(g,'cd /work; for i in 1 2 3 4 5 6 7 8 9 10; do echo PROBE_$i; zuno-rescue bind /work/installed.img /work/installed.luks-header /work/probes/binding-$i || echo REFUSAL_$i; done; sync',500)
        check(g,'cd /work; for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do dev=$(losetup --read-only --find --show --partscan installed.img); '
           'if test -b "$dev"p6; then echo PRESENT; else echo WAIT; fi; '
           'if ! cryptsetup luksUUID "$dev"p6 >/dev/null; then echo UUID_FAILED; fi; losetup -d "$dev"; done; echo DONE_DEVICES',180)
        g.shutdown('sync; poweroff -f')
    finally:g.close()
t=trace(log,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,'PROBE_1','PROBE_10','DONE_DEVICES','reboot: Power down'])
strict_fsck(t,'C2ROOT')
h=re.findall(r'BINDING_CREATED sha256=([a-f0-9]{64})',t)
need(t.replace('ZUNO_RESCUE# ','').splitlines().count('WAIT')+t.replace('ZUNO_RESCUE# ','').splitlines().count('PRESENT')==20 and 'not found' not in t,'all probes executed')
need(len(h)+t.count('REFUSAL_')==10 and len(set(h))<=1 and stamp(disk)==initial and stamp(rescue)==s,'diagnostic integrity')
result=dict(arch=arch,failed=sha(bad),original_unchanged=True,successful_binds=len(h),refusals=t.count('REFUSAL_'),unique=len(set(h)),absent_nodes=t.replace('ZUNO_RESCUE# ','').splitlines().count('WAIT'),uuid_failures=t.count('UUID_FAILED'),log=sha(log))
write(out/'diagnostic.json',result)
print(result)
