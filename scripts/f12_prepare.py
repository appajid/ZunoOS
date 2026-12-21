"""Check stock partition hashes and empty Windows paths, then copy only the installer to Files."""
import subprocess,sys,tempfile,runpy
from pathlib import Path
from f12_common import (support as vm,scripts,rescue,source,disks,logs,last,need,save,read,exe,
                        exe_pin,frozen,sha,roots,disk_check)
need(sys.argv[1].isdigit(),'attempt')
label='prepare-'+sys.argv[1]
parent,_=last('update')
out=logs/label
out.mkdir()
child=disks/(label+'.qcow2')
need(not child.exists() and not child.is_symlink(),'fresh disk')
frozen(rescue,source['rescue'])
need(sha(exe)==exe_pin,'installer')
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,child],check=True)
log=out/'inspection.log'
keys=read(scripts.parent/'config/c2-credentials.local.json')['arm64']
with tempfile.TemporaryDirectory(dir=disks) as name:
    tmp=Path(name)
    pad=tmp/'installer.raw'
    pad.write_bytes(exe.read_bytes()+bytes(-exe.stat().st_size%512))
    pad.chmod(0o400)
    devices=vm['disk_args'](child,'qcow2','f12-clean')+vm['disk_args'](pad,'raw','f12-installer',True)
    g=vm['Guest']('arm64',rescue,log,tmp,devices,readonly=True,prioritize_os_disk=True)
    try:
        vm['prompt'](g)
        vm['check'](g,'test "$(cat /sys/block/vdb/serial)" = f12-clean; test "$(cat /sys/block/vdc/serial)" = f12-installer; test "$(blockdev --getro /dev/vdc)" = 1; mkdir /run/readback; sha256sum /dev/vdb4 /dev/vdb5',timeout=420)
        trace=log.read_text(errors='replace')
        for slot,num in [('A',4),('B',5)]:
            need(roots[slot]['partition_sha256']+f'  /dev/vdb{num}' in trace,'partition '+slot)
        print('Signed A and stock B partition hashes matched')
        g.send('IFS= read -r key; printf %s "$key" | cryptsetup open --key-file - /dev/vdb6 workspace && echo F12_OPEN; unset key')
        g.send(keys['disk'])
        g.wait('F12_OPEN')
        vm['check'](g,'mount -o ro,noload /dev/mapper/workspace /run/readback; cd /run/readback; test -d zuno-user; '
             'test ! -e zuno-runtime/fex-wine.squashfs; test ! -e zuno-windows; test ! -e zuno-user/7z2606-x64.exe; '
             'test -z "$(find . -iname 7zFM.exe -o -iname 7z.exe -o -iname wineserver64 -o -name drive_c -o -name fex-wine.squashfs)"; '
             'echo F12_NO_WINDOWS_NO_RUNTIME; cd /; umount /run/readback')
        vm['check'](g,'mount /dev/mapper/workspace /run/readback; cd /run/readback/zuno-user; '
            'test ! -e 7z2606-x64.exe; test ! -L 7z2606-x64.exe; umask 077; '
            f'head -c {exe.stat().st_size} /dev/vdc >7z2606-x64.exe; echo "{exe_pin}  7z2606-x64.exe" | sha256sum -c -; '
            'chown --reference=. 7z2606-x64.exe; stat -c "%u %g %s %a" 7z2606-x64.exe; sync; cd /; umount /run/readback; '
            'cryptsetup close workspace; echo F12_ONLY_INSTALLER_STAGED')
        g.shutdown('poweroff -f')
    finally:
        g.close()
        runpy.run_path(str(scripts/'fresh-apps-ui.py'))['host']['previous']['credentials_absent'](log,keys)
child.chmod(0o400)
trace=log.read_text(errors='replace')
need('F12_NO_WINDOWS_NO_RUNTIME' in trace and 'F12_ONLY_INSTALLER_STAGED' in trace and '7z2606-x64.exe: OK' in trace,'empty state')
save(out/'result.json',dict(disk=disk_check(child,parent),parent=parent.name,roots=roots,installer=exe_pin))
print('Empty Windows state verified and only installer delivered')
