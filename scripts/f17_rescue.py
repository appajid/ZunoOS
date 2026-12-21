"""Boot actual rescue overlays from GRUB. Require correct console or explicit refusal."""
from f17_variants import *
serial()
arch,run,attempt,*tests=sys.argv[1:]
need(arch in ('amd64','arm64') and run.isdigit() and attempt.isdigit(),'parameters')
base=hd/arch/('variants-'+run)
info=read(base/'result.json')
need(info['release'] is False,'variants only')
expect={'status8':'checker status=8','status4':'checker status=4','damaged':'checker status=4','missing':'checker-unavailable status=127','incomplete':'incomplete status=1'}
def boot(mode):
    need(mode in modes,'test')
    disk=bulk/arch/('variants-'+run)/(mode+'.qcow2')
    frozen(disk,info['variants'][mode])
    out=base/(mode+'-'+attempt)
    out.mkdir()
    log=out/'boot.log'
    print('Starting',mode,time.time(),flush=True)
    with tempfile.TemporaryDirectory(dir=bulk) as t:
        g=support['Guest'](arch,disk,log,Path(t),[],readonly=True,image_format='qcow2',prioritize_os_disk=True)
        try:
            if mode=='good':
                support['prompt'](g)
                support['check'](g,'test "$(findmnt -rn -o SOURCE /)" = /dev/vda3; test "$(blkid -s LABEL -o value /dev/vda3)" = C2ROOT; test "$(blockdev --getro /dev/vda3)" = 1; findmnt -rn -o OPTIONS / | grep -Eq "(^|,)ro(,|$)"; test -s /etc/zunoos/install-source.pin; echo F17_RESCUE_CONSOLE_VERIFIED')
                g.shutdown('poweroff -f')
            else:
                g.wait('ZUNO_RESCUE_FS REFUSED',timeout=220)
                need(g.process.wait(timeout=40)==0,'failure did not power off')
        finally:g.close()
    trace=log.read_text(errors='replace').replace('\r','')
    need('ZunoOS independent rescue' in trace and 'File system check failed but did not detect errors' not in trace and 'Kernel panic' not in trace,'wrong initramfs')
    if mode=='good':
        ordered(trace,['ZUNO_RESCUE_FS BEGIN device=/dev/vda3 mode=read-only',*[f'Pass {i}:' for i in range(1,6)],'C2ROOT:','ZUNO_RESCUE_FS VERIFIED','ZUNO_RESCUE#','F17_RESCUE_CONSOLE_VERIFIED','STEP_RC=0','reboot: Power down'])
        need('ZUNO_RESCUE_FS REFUSED' not in trace,'unexpected refusal')
    else:
        if mode=='damaged' and 'F17_DAMAGE_RC=0' in (base/'build.log').read_text(errors='replace').splitlines():
            expect[mode]='warning status=0'
        ordered(trace,['ZUNO_RESCUE_FS REFUSED reason='+expect[mode],'Rescue disk check incomplete','reboot: Power down'])
        need(not re.search(r'ZUNO_RESCUE#|ZUNO_RESCUE_FS VERIFIED|offline installation / rescue console|Running /scripts/local-bottom',trace),'continued after failure')
        if mode=='damaged':
            need('Free inodes count wrong' in trace and 'F17 simulated checker' not in trace,'actual inconsistency detection missing')
    frozen(disk,info['variants'][mode])
    save(out/'verified.json',dict(arch=arch,mode=mode,trace=sha(log),release=False,console=mode=='good',expected=expect.get(mode,'verified')))
    print('PASS',mode,time.time(),flush=True)
for m in (tests or modes):boot(m)
