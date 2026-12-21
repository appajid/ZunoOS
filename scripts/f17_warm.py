"""Test early RAUC activation on an isolated copy. No shell or changes to signed roots."""
from f17_common import *
arch,phase,n=sys.argv[1:]
need(arch in ('amd64','arm64') and phase in ('fixture','warm','baseline') and n.isdigit(),'arguments')
logs,disks=hd/arch,bulk/arch
record=read(next(logs.glob('androidkeep-*/result.json')))
src=Path(record['parent'])
frozen(src,record['digest'])
label=phase+'-'+n
out=logs/label
disk=disks/(label+'.qcow2')
need(not out.exists() and not disk.exists() and not disk.is_symlink(),'new only')
if phase=='fixture':
    out.mkdir()
    rescue=package/'media'/arch/'managed-alpha-rescue.img'
    need(sha(package/'release-index.json')==read(original_hd/'amd64/inputs.json')['index'],'index')
    digest=next(i['sha256'] for i in read(package/'release-index.json')['artifacts'] if i['path']==str(rescue.relative_to(package)))
    print('begin SHA-256',time.time(),flush=True)
    frozen(rescue,digest)
    print('end SHA-256, start independent inspector',time.time(),flush=True)
    import f17_fs
    f17_fs.inspect(arch,rescue,digest,out)
    print('inspector exited, begin rescue',time.time(),flush=True)
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',src,disk],check=True)
    with tempfile.TemporaryDirectory(dir=disks) as t:
        g=support['Guest'](arch,rescue,out/'rescue.log',Path(t),support['disk_args'](disk,'qcow2','f17-child'),readonly=True,prioritize_os_disk=True)
        try:
            support['prompt'](g)
            support['check'](g,'test "$(cat /sys/block/vdb/serial)" = f17-child; part=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdb*); test -b "$part"; '
                'mkdir /run/test; mount "$part" /run/test; cd /run/test/grub; test ! -e original-f17.cfg; test "$(grep -c "^linux " grub.cfg)" = 1; '
                '! grep -Eq "debug_shell|systemd.wants=rauc" grub.cfg || exit 1; cp grub.cfg original-f17.cfg; '
                "sed '/^linux /s/$/ systemd.wants=rauc.service/' original-f17.cfg >grub.cfg; "
                'grep -q "^linux .*systemd.wants=rauc.service" grub.cfg; sha256sum original-f17.cfg grub.cfg; sync; cd /; umount /run/test')
            g.shutdown('poweroff -f')
        finally:g.close()
    disk.chmod(0o400)
    save(out/'result.json',dict(parent=str(src),disk=checkdisk(disk,src)))
    print('Ready',arch,label)
    sys.exit()
if phase=='warm':
    from f16_common import get
    src=get(disks,logs,'fixture')
desk=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
def flow(ui):
    need(len(ui.q.execute('query-cpus-fast'))==4 and ui.q.execute('query-memory-size-summary')['base-memory']==4*1024**3,'profile')
    time.sleep(1.2)
    ui.snap('desktop')
desk['exercise'](arch,'notepad',label,str(src.with_suffix('')),'reboot',location=(bulk,hd),workflow=flow,expected_slot='B',expected_version='1.3.16',control_root=bulk,screenshot_dir=out,home_shutdown=True)
trace=(out/'boot.log').read_text(errors='replace')
ordered(trace,['GRUB_SELECT slot=B','ZUNO_M8 FRAME','CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.16','LOGIN_ACTIVE','reboot: Power down'])
need(not re.search('Kernel panic|Oops:|oom-kill:|Out of memory:|EXT4-fs error|SQUASHFS error|HEALTH_FAILED|CONFIRM_RETRY',trace),'boot health')
def stamp(token):
    return float(re.search(r'\[\s*([0-9.]+)\] [^\n]*?'+token,trace).group(1))
frame=stamp('ZUNO_M8 FRAME')
confirm=stamp('CONFIRM_MARKED')
save(out/'result.json',dict(parent=str(src),frame=frame,mark=confirm,delta=round(confirm-frame,3),healthy=stamp('HEALTHY slot=B'),disk=checkdisk(disk,src)))
print('PASS',arch,label,frame,confirm,flush=True)
