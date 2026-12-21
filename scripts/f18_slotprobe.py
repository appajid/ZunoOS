"""Compare the signed and diagnostic binders on identical image/header pairs."""
from core06_files import *
import tarfile
p,inv,assets=frozen()
vm=salvage['vm']
tools=good('slottool','both')
tool=scratch/('build-'+tools.name)/'bin'/arch/'zuno-rescue'
h=sha(tool)
need(h==read(tools/'verified.json')['tools'][arch],'engineering tool')
parent=scratch/('slotblank-'+arch+'-1')/arch/'workspace.qcow2'
s=stamp(parent)
work.mkdir()
child=work/'probe.qcow2'
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,child],check=True)
archive=work/'tool.tar'
with tarfile.open(archive,'x') as f:f.add(tool,arcname='binder')
archive.chmod(0o400)
rescue=release/media(arch)
before=verified_asset(arch,media,assets)
log=out/'compare.log'
dev=vm['disk_args'](child,'qcow2','probe-copy')+vm['disk_args'](archive,'raw','lab-tool',True)
with tempfile.TemporaryDirectory(dir=work) as tmp:
    g=vm['Guest'](arch,rescue,log,Path(tmp),dev,readonly=True,image_format='raw',prioritize_os_disk=True)
    try:
        vm['prompt'](g)
        check=vm['check']
        check(g,'test "$(cat /sys/block/vdb/serial)" = probe-copy; test "$(findmnt -n -o SOURCE /work)" = /dev/vdb; '
              'test "$(cat /sys/block/vdc/serial)" = lab-tool; test "$(blockdev --getro /dev/vdc)" = 1; '
              'cd /work; mkdir lab; cd lab; tar xf /dev/vdc; chmod 0500 binder; '
              f'echo "{h}  binder" | sha256sum -c; sha256sum /work/installed.luks-header >header.before')
        check(g,'cd /work/lab; i=0; while [ "$i" -lt 30 ]; do i=$((i+1)); '
              'echo STOCK_$i; zuno-rescue bind /work/installed.img /work/installed.luks-header /work/lab/o$i || echo STOCK_FAIL_$i; '
              'echo VARIANT_$i; ./binder bind /work/installed.img /work/installed.luks-header /work/lab/v$i; '
              'cmp v1 v$i; if test -e o$i; then cmp o$i v$i; fi; done; echo COMPARISON_DONE',900)
        check(g,'cd /work/lab; dd if=/dev/zero of=bad-header bs=1M count=16 status=none; '
              'if ./binder bind /work/installed.img /work/lab/bad-header /work/lab/invalid; then exit 1; fi; '
              'test ! -e invalid; if ./binder bind /work/installed.img /work/installed.luks-header /work/lab/v1; then exit 1; fi; '
              'cmp v1 v30; sha256sum -c header.before; echo SAFEGUARDS_PASS')
        g.shutdown('sync; poweroff -f')
    finally:g.close()
t=trace(log,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,'binder: OK','STOCK_1','VARIANT_30','COMPARISON_DONE','SAFEGUARDS_PASS','reboot: Power down'])
strict_fsck(t,'C2ROOT')
errors=t.count('STOCK_FAIL_')
values=re.findall(r'BINDING_CREATED sha256=([a-f0-9]{64})',t)
need(0<=errors<30 and len(values)==60-errors and len(set(values))==1 and 'not found' not in t,'complete trials and identical bindings')
need(stamp(rescue)==before and stamp(parent)==s,'source stability')
v=dict(arch=arch,stock_refusals=errors,comparison_passes=30,stock_passes=30-errors,sha256=values[0],log=sha(log),tool=h,engineering_only=True)
write(out/'verified.json',v)
print(v)
