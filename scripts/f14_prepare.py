import subprocess,sys,tempfile,runpy
from pathlib import Path
from f14_common import (support as vm,scripts,rescue,source,disks,logs,last,need,save,read,exe,
                        editor_sha as exe_pin,bulk,hd,pin,baseline,frozen,sha,roots,disk_check)
need(sys.argv[1].isdigit(),'attempt')
label='prepare-'+sys.argv[1]
import re
need(sys.argv[2].isdigit(),'build')
folder='build-'+sys.argv[2]
parent=bulk/folder/'preview.qcow2'
frozen(parent,read(hd/folder/'artifacts.json')['preview.qcow2']['sha256'])
a=re.search(r'([0-9a-f]{64})  /dev/vdb4',(hd/folder/'assembly.log').read_text(errors='replace'))[1]
roots=dict(roots,A={'partition_sha256':a})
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
    devices=vm['disk_args'](child,'qcow2','f14-clean')+vm['disk_args'](pad,'raw','f14-installer',True)
    g=vm['Guest']('arm64',rescue,log,tmp,devices,readonly=True,prioritize_os_disk=True)
    try:
        vm['prompt'](g)
        vm['check'](g,'test "$(cat /sys/block/vdb/serial)" = f14-clean; test "$(cat /sys/block/vdc/serial)" = f14-installer; test "$(blockdev --getro /dev/vdc)" = 1; mkdir /run/readback; sha256sum /dev/vdb4 /dev/vdb5',timeout=420)
        trace=log.read_text(errors='replace')
        for slot,num in [('A',4),('B',5)]:
            need(roots[slot]['partition_sha256']+f'  /dev/vdb{num}' in trace,'partition '+slot)
        print('Preview A and untouched B partition hashes matched')
        g.send('IFS= read -r key; printf %s "$key" | cryptsetup open --key-file - /dev/vdb6 workspace && echo F14_OPEN; unset key')
        g.send(keys['disk'])
        g.wait('F14_OPEN')
        vm['check'](g,'mount -o ro,noload /dev/mapper/workspace /run/readback; cd /run/readback; test -d zuno-user; '
             'test ! -e zuno-windows/npp-prefix; test -f zuno-windows/.installed; '
             f'echo "{pin}  zuno-runtime/fex-wine.squashfs" | sha256sum -c -; '
             f'echo "{baseline["zip"]}  zuno-windows/prefix/drive_c/work/zuno.zip" | sha256sum -c -; '
             'echo F14_BEFORE_EDITOR; cd /; umount /run/readback')
        vm['check'](g,'mount /dev/mapper/workspace /run/readback; cd /run/readback/zuno-user; '
            'test ! -e npp.exe; test ! -L npp.exe; umask 077; '
            f'head -c {exe.stat().st_size} /dev/vdc >npp.exe; echo "{exe_pin}  npp.exe" | sha256sum -c -; '
            'test ! -e altered.exe; test ! -L altered.exe; cp npp.exe altered.exe; '
            'printf X | dd of=altered.exe bs=1 count=1 conv=notrunc status=none; '
            'test "$(stat -c %s altered.exe)" = "$(stat -c %s npp.exe)"; sha256sum altered.exe; '
            'chown --reference=. altered.exe npp.exe; stat -c "%u %g %s %a" npp.exe; sync; cd /; umount /run/readback; '
            'cryptsetup close workspace; echo F14_FIXTURES_STAGED')
        g.shutdown('poweroff -f')
    finally:
        g.close()
        runpy.run_path(str(scripts/'fresh-apps-ui.py'))['host']['previous']['credentials_absent'](log,keys)
child.chmod(0o400)
trace=log.read_text(errors='replace')
need('F14_BEFORE_EDITOR' in trace and 'F14_FIXTURES_STAGED' in trace and 'npp.exe: OK' in trace,'initial state')
save(out/'result.json',dict(disk=disk_check(child,parent),parent=parent.name,roots=roots,installer=exe_pin))
print('7-Zip and runtime verified and installer and negative control delivered')
