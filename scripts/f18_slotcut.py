"""Cut a disposable VM during a verified write. Require independently observed partial B."""
from core06_lab import *
image=art/'preview.squashfs'
need(sha(image)==spec['root_sha256'] and image.stat().st_size==spec['root_bytes'],'target image')
sample=runpy.run_path(str(scripts/'test-fresh-recovery-1311.py'))['sample']
late=int(spec['root_bytes']*0.95)//4096
first,last=sample(image,0),sample(image,late)
def chunk(i):
    return f'dd if=/dev/vda5 bs=4096 skip={i} count=1 status=none | sha256sum | cut -c1-64'
def interrupt(g):
    note_check(g)
    check(g,'sha256sum /dev/vda4 >/run/rootA; cat /run/rootA; '
          f'early=$({chunk(0)}); late=$({chunk(late)}); test "$early" != "{first}"; test "$late" != "{last}"; '
          'echo OLD_BLOCKS "$early" "$late"; printf %s "$late" >/run/late',600)
    g.send('/usr/lib/zunoos/zuno-update stage managed-alpha-update.raucb >/run/request 2>&1 &')
    g.wait('ZUNO_TRUST VERIFIED manifest_sha256='+spec['update']['manifest_sha256']+' payload_verity=1',timeout=700)
    g.wait('50% Copying image to rootfs.1',timeout=900)
    check(g,'pid=$(systemctl show -p MainPID --value rauc.service); test "$pid" -gt 1; kill -STOP "$pid"; sync; '
          f'early=$({chunk(0)}); late=$({chunk(late)}); test "$early" = "{first}"; test "$late" = "$(cat /run/late)"; '
          'echo CUT_BLOCKS "$early" "$late"; grep -Ex "[0-9a-f]{32} A pending" /state/rauc/update-receipt; '
          'grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"; echo PARTIAL_B_VERIFIED',150)
    g.process.kill()
    need(g.process.wait(timeout=30)==-9,'cut exit')
def cut_trial(parent=None):
    disk=controlled('cut',parent=parent,interrupt=interrupt)
    log=logs/'cut/control.log'
    t=trace(log,['OLD_BLOCKS','ZUNO_TRUST VERIFIED','50% Copying image to rootfs.1','CUT_BLOCKS',' A pending','ORDER=A B','PARTIAL_B_VERIFIED'])
    need(not re.search(r'INSTALL_WORKER_COMPLETE|Copying image to rootfs.1 done|reboot: Power down',t),'missed cut')
    old,new=[re.search(prefix+r' ([0-9a-f]{64}) ([0-9a-f]{64})',t).groups() for prefix in ('OLD_BLOCKS','CUT_BLOCKS')]
    need(old[0]!=first and new==(first,old[1]) and new[1]!=last,'partial B evidence')
    a=re.search(r'([0-9a-f]{64})  /dev/vda4',t).group(1)
    print(arch,'mid-write stop verified, booting cut child')
    recovered=files_boot(disk,'recovered','A','1.3.10')
    root_a=hash_root(recovered,folder,2**30,'A')
    need(root_a['partition_sha256']==a,'original A unchanged')
    extra={}
    if live_r3:
        need(root_a==source_receipt['initial_A'],'A differs from clean install')
        def read_b(child):
            return hash_root(child,folder,spec['root_bytes'],'B')
        initial_b=read_b(seed)
        partial=read_b(disk)
        need(partial==read_b(recovered) and partial['prefix_sha256'] not in
             (spec['root_sha256'],initial_b['prefix_sha256']),'partial B persisted across restart')
        extra=dict(initial_B=initial_b,partial_B=partial,recovered_B_unchanged=True)
    return dict(**extra,**(packet if signed_r2 or live_r3 else {'index':packet['index']}),arch=arch,manifest=spec['update']['manifest_sha256'],cut_log=sha(log),
       simulation='QEMU process stop at 50% copy, RAUC paused and guest synced',blocks=[0,late],before=old,after=new,target=[first,last],
       notes=salvage['hashes'],recovered_A=root_a,disk=stamp(recovered))

if __name__=='__main__':
    record_control(cut_trial())
    print('PASS',arch,'partial B, A unchanged, note previews recovered')
