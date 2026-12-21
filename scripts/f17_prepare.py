from f17_common import *
proof=verify()
print('Index and inputs verified')
need(not origin.stat().st_mode & 0o222 and all(not Path(row['filename']).stat().st_mode&0o222 for row in json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',origin]))),'read-only source')
disk=disks/'inputs.qcow2'
need(not disk.exists() and not disk.is_symlink(),'new child')
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',origin,disk],check=True)
keys=read(scripts.parent/'config/c2-credentials.local.json')['amd64']
log=logs/'prepare.log'
with tempfile.TemporaryDirectory(dir=disks) as tmp:
    tmp=Path(tmp)
    medium=tmp/'input.tar'
    with tarfile.open(medium,'x') as t:t.add(installer,arcname=installer.name,recursive=False)
    dev=support['disk_args'](disk,'qcow2','child')+support['disk_args'](medium,'raw','installer',True)
    g=support['Guest']('amd64',rescue,log,tmp,dev,readonly=True,prioritize_os_disk=True)
    try:
        support['prompt'](g)
        support['check'](g,'test "$(cat /sys/block/vdb/serial)" = child; test "$(cat /sys/block/vdc/serial)" = installer; mkdir /run/state; echo "'+rootsha+'  /dev/vdb5" | sha256sum -c',timeout=480)
        state(g,keys['disk'])
        support['check'](g,'mount /dev/mapper/appstate /run/state; cd /run/state; test -f installation-complete; test ! -e zuno-windows/.installed; test ! -e zuno-notepad/prefix; cd zuno-user; test ! -e 7z2606-x64.exe; tar xf /dev/vdc; chown --reference=. 7z2606-x64.exe; chmod 600 7z2606-x64.exe; echo "'+proof['installer']+'  7z2606-x64.exe" | sha256sum -c; df -k .; cd /; sync; umount /run/state; cryptsetup close appstate',timeout=220)
        g.shutdown('poweroff -f')
    finally:
        g.close()
        runpy.run_path(str(scripts/'fresh-apps-ui.py'))['host']['previous']['credentials_absent'](log,keys)
disk.chmod(0o400)
save(logs/'inputs.json',dict(proof,source=str(origin),parent=sha(origin),disk=checkdisk(disk,origin),B=rootsha))
print('Fresh 1.3.16 B and installer ready')
