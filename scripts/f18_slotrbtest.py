"""Run the embedded binder on a fresh child of the original R1 workspace."""
from core06_r2 import *
b,img=built()
need(result('boot')['rescue']==b['sha256'],'boot first')
parent=scratch/('slotblank-'+arch+'-1')/arch/'workspace.qcow2'
s=stamp(parent)
prior_probe=read(good('slotprobe',arch)/'verified.json')
need(prior_probe['tool']==b['tool'],'controlled comparison')
vm=runpy.run_path(str(scripts/'storage-profile-rescue.py'))
work.mkdir()
child=work/'workspace.qcow2'
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,child],check=True)
log=out/'binding.log'
with tempfile.TemporaryDirectory(dir=work) as tmp:
    g=vm['Guest'](arch,img,log,Path(tmp),vm['disk_args'](child,'qcow2','qa-work'),readonly=True,image_format='raw',prioritize_os_disk=True)
    try:
        vm['prompt'](g)
        check=vm['check']
        check(g,'test "$(cat /sys/block/vdb/serial)" = qa-work; test "$(findmnt -n -o SOURCE /work)" = /dev/vdb; '
              'test "$(blockdev --getro /dev/vda)" = 1; test "$(command -v zuno-rescue)" = /usr/bin/zuno-rescue; '
              f'echo "{b["tool"]}  /usr/bin/zuno-rescue" | sha256sum -c; '
              'cd /work; mkdir rb; cd rb; sha256sum /work/installed.luks-header >header.before')
        check(g,'cd /work/rb; i=0; while [ "$i" -lt 30 ]; do i=$((i+1)); '
              'echo TRIAL_$i; zuno-rescue bind /work/installed.img /work/installed.luks-header /work/rb/test$i; '
              'cmp test1 test$i; done; echo ALL_BINDINGS_MATCH',900)
        check(g,'cd /work/rb; dd if=/dev/zero of=invalid bs=1M count=16 status=none; '
              'if zuno-rescue bind /work/installed.img /work/rb/invalid /work/rb/refused; then exit 1; fi; '
              'test ! -e refused; echo BAD_HEADER_REFUSED; '
              'if zuno-rescue bind /work/installed.img /work/installed.luks-header /work/rb/test1; then exit 1; fi; '
              'cmp test1 test30; sha256sum -c header.before; echo OVERWRITE_REFUSED')
        g.shutdown('sync; poweroff -f')
    finally:g.close()
t=trace(log,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,'/usr/bin/zuno-rescue: OK',
    'TRIAL_1','TRIAL_30','ALL_BINDINGS_MATCH','ZUNO_RESCUE REFUSED','BAD_HEADER_REFUSED','ZUNO_RESCUE REFUSED existing output refused',
    '/work/installed.luks-header: OK','OVERWRITE_REFUSED','reboot: Power down'])
strict_fsck(t,'C2ROOT')
values=re.findall(r'BINDING_CREATED sha256=([a-f0-9]{64})',t)
need(values==[prior_probe['sha256']]*30 and t.count('ZUNO_RESCUE REFUSED')==2 and 'not found' not in t,'consistent binding')
need(stamp(img)==b['stamp'] and stamp(parent)==s,'sources stable')
write(out/'verified.json',dict(arch=arch,rescue=b['sha256'],tool=b['tool'],bindings=len(values),sha256=values[0],
       invalid_refused=True,overwrite_refused=True,log=sha(log)))
print(arch,'PASS 30/30 embedded binds with identical known digest, both refusals')
