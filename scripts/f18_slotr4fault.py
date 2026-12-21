"""Negative controls on children only. No passwords are supplied to these guests."""
from time import monotonic
import sys
signed=sys.argv[1].startswith('slotr4integrity-')
if signed:
    from core06_signed_r4 import *
    prior,pick,base=previous_run('picker','read-files')
    build,v=r4_job('make',arch)
    need(meta['build']==build.name and pick['confirmed_B']['prefix_sha256']==ref['B']
         and pick['initial_A']['partition_sha256']==ref['A'],'installed pair')
    folder.mkdir(parents=True)
    (out/arch).mkdir()
else:
    from core06_r4 import *
    base=boot_parent()
    build,v=r4_job('make',arch)
    need(r4_job('trial',arch)[1]['build']==build.name,'verified boot parent')
Guest=runpy.run_path(str(scripts/'run-managed-alpha-qemu.py'))['Guest']
need(sha(build/'assembly.log')==v['assembly'],'guard inputs')
t=(build/'assembly.log').read_text(errors='replace')
cmd=(scripts/'core06-guard-faults.sh').read_text().replace('@SCRIPT_SHA@',v['guard'])
for tag,file in [('KERNEL','kernel'),('INIT','initrd')]:
    pin,=re.findall(r'(?m)^([0-9a-f]{64})  boot/zuno-guard-'+file+r'\s*$',t)
    cmd=cmd.replace('@'+tag+'@',pin)
reasons={'damaged':'digest','wrong':'slot-device','missing':'missing-verifier','short':'verifier-error'}
targets=[(overlay(base,folder/(mode+'.qcow2')),'qcow2','r3-'+mode) for mode in reasons]
log=out/'fixtures.log'
t=assemble(cmd,targets,log)
need('FAILED_LINE_' not in t and 'DAMAGED_OFFSET 1048576' in t,'fault creation')
refused={}
for mode,(child,_,_) in zip(reasons,targets,strict=True):
    need('GUARD_FAULT_READY_'+mode in t.splitlines(),'fixture '+mode)
    child.chmod(0o400)
    lineage(child,base)
    active=overlay(child,folder/(mode+'-boot.qcow2'))
    print(arch,'refusal test',mode)
    log=out/arch/(mode+'.log')
    dev=['-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet']
    start=monotonic()
    with tempfile.TemporaryDirectory(dir=folder) as td:
        tmp=Path(td)
        if arch=='arm64':
            dtb=tmp/'qemu.dtb'
            runpy.run_path(str(scripts/'prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
            dev+=['-dtb',str(dtb)]
        g=Guest(arch,active,log,tmp,dev,image_format='qcow2',arm_device_tree=arch=='arm64',
                prioritize_os_disk=True,memory_mib=2048)
        try:
            reason='ZUNO_ROOT REFUSED reason='+reasons[mode]
            blocked='ZUNO_ROOT BLOCKED before_mount=1'
            restart='reboot: Restarting system'
            expect=['GRUB_SELECT slot=B',reason,blocked,restart,'GRUB_SELECT slot=A']
            if mode in ('damaged','wrong'):
                expect += ['ZUNO_ROOT VERIFIED slot=A bytes=1073741824 sha256='+ref['A'],
                           'Running /scripts/local-bottom','M12_BOOT_TRIAL slot=A try=0','Enter passphrase for ']
            else:
                expect += [reason,blocked,restart,'NO_BOOTABLE_SLOT recovery_media_required=1']
            for marker in expect:g.wait(marker,timeout=280)
        finally:g.close()
    text=trace(log,expect)
    if mode=='short':need(text.count('GUARD_TEST_SHORT_READ_4096')==2,'partial reader ran')
    bad='fsck.squashfs|M12_ENCRYPTED_STATE_UNLOCKED|LOGIN_ACTIVE|CONFIRM_MARKED|HEALTHY slot=|SQUASHFS error|oom-kill|ZUNO_ROOT VERIFIED slot=B'
    need(not re.search(bad,text) and re.findall('GRUB_SELECT slot=([AB])',text)==['B','A'],'unexpected success')
    segments=text.split('GRUB_SELECT slot=A')
    fail=segments[0] if mode in ('damaged','wrong') else text
    need(not re.search('Running /scripts/local-bottom|M12_BOOT_TRIAL|Enter passphrase|ZUNO_ROOT VERIFIED',fail),
         'advanced after refusal')
    need(text.count(reason)==text.count(blocked)==(1 if mode in ('damaged','wrong') else 2),'refusal count')
    active.chmod(0o400)
    lineage(active,child)
    refused[mode]=dict(reason=reasons[mode],log=sha(log),outcome='verified-A-prompt' if mode in ('damaged','wrong')
                       else 'recovery-required',seconds=round(monotonic()-start,2))
    print(arch,mode,refused[mode]['outcome'])
if signed:
    need(stable(base)==pick['disk'],'installed parent')
else:
    need(boot_parent()==base,'unchanged parent')
finish(**(dict(parent=prior.name,binding=pick["binding"]) if signed else {}),build=build.name,refused=refused,fixtures=sha(out/'fixtures.log'),recipe=sha(scripts/'core06-guard-faults.sh'))
print('PASS',arch,'four refusal scenarios')
