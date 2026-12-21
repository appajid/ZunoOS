"""Independent app-level test. Run Windows 7z.exe on a disposable child after both ordinary boots."""
import base64,hashlib,runpy,sys,time
from pathlib import Path
scripts=Path(__file__).resolve().parent
common=runpy.run_path(str(scripts/'f9-arm.py'))
bulk,hd,prior,disks,logs,need,read,save,frozen,disk_check,rescue,sha=(common[n] for n in
    ('bulk','hd','prior','disks','logs','need','read','save','frozen','disk_check','rescue','sha'))
pressure=runpy.run_path(str(scripts/'check-1312-r2-pressure.py'))
desktop=pressure['session']['desktop']
expected=read(prior/'signed-1/arm64/baseline/result.json')
parent=disks/'cold.qcow2'
frozen(parent,read(logs/'cold/result.json')['disk'])
need(sys.argv[1].isdigit(),'attempt')
phase='extract-'+sys.argv[1]
fixture=phase+'-fixture'
out=logs/phase
helper=scripts/'f8/archive-test.sh'
need(sha(helper)==expected['qa_script'],'qualified CLI helper')
script=base64.b64encode(helper.read_bytes()).decode()
def checked(image):
    need(image==rescue and not image.stat().st_mode&0o222,'rescue path')
    digest=sha(image)
    need(digest==read(logs/'source.json')['rescue'],'rescue hash')
    return digest
pressure['prepare']('arm64',disks,logs/fixture,parent,dict(package=rescue.parents[2],sha=checked))
disk_check(disks/(fixture+'.qcow2'),parent)
print('Independent child prepared')
def command(g,cmd):
    g.offset=g.log.stat().st_size
    marker=f'F9_DONE_{time.monotonic_ns()}'
    g.send(f'(set -e; {cmd}); echo F9_EXIT=$?; echo {marker}')
    trace=g.wait(marker,timeout=180).decode(errors='replace').replace(chr(13),'')
    need('F9_EXIT=0' in trace.splitlines(),'guest operation')
    return trace
def verify(ui):
    g=ui.guest
    need('-virtfs' not in g.process.args and not any('zuno-fex-' in str(s) for s in g.process.args),'local only')
    command(g,'test ! -b /dev/vdb; test -f /run/zuno-fex/ready; grep -F " /run/fex/root squashfs ro," /proc/mounts; '
              'test -f /state/zuno-windows/.installed; umask 022; echo '+script+' | base64 -d >/run/f9-test; chmod 444 /run/f9-test')
    # Reuse the F8 restored-data branch. It refuses a pre-existing extraction destination.
    data=command(g,'systemd-run --pipe --wait -p User=zuno-windows -p Group=65534 -p SupplementaryGroups=zuno-app '
             '-p WorkingDirectory=/state/zuno-windows -p PrivateNetwork=yes -p PrivateDevices=yes '
             '-p PrivateTmp=yes -p ProtectHome=yes -p ProtectSystem=strict -p UMask=0077 -p NoNewPrivileges=yes '
             '-p RuntimeDirectory=f9check -p ReadWritePaths=/state/zuno-windows -p MemoryHigh=384M -p MemoryMax=768M '
             '-p BindReadOnlyPaths=/run/fex/merged:/usr -p InaccessiblePaths="/state/zuno-user /state/identity /state/zuno-documents" '
             '/usr/bin/env -i HOME=/state/zuno-windows PATH=/run/fex/bin:/usr/bin:/bin XDG_RUNTIME_DIR=/run/f9check '
             'FEX_ROOTFS=/run/fex/root FEX_DISABLEL2CACHE=1 FEX_DYNAMICL1CACHE=1 WINEDEBUG=fixme-all '
             'WINEPREFIX=/state/zuno-windows/prefix WINEARCH=win64 WINEDLLOVERRIDES=mscoree,mshtml,winemenubuilder.exe=d '
             'LANG=C.UTF-8 /bin/bash /run/f9-test restored')
    (out/'archive.txt').write_text(data)
    need(data.count('Everything is Ok')==2 and 'F8_ARCHIVE_OK' in data.splitlines() and 'Finished with result: success' in data.splitlines() and
         expected['zip']+'  work/zuno.zip' in data and expected['member']+'  verify-restored/journey.txt' in data,'7-Zip test and extract')
desktop['exercise']('arm64','desktop',phase,fixture,'reboot',location=(bulk,hd),expected_slot='B',expected_version='1.3.16',
                    memory_mib=1024,qa_serial_setup=pressure['restore_boot'],workflow=verify)
result=disk_check(disks/(phase+'.qcow2'),disks/(fixture+'.qcow2'))
trace=(out/'boot.log').read_text(errors='replace')
need(trace.count('GRUB_SELECT slot=')==1 and 'HEALTHY slot=B version=1.3.16' in trace and 'reboot: Power down' in trace,'stable B')
save(out/'verified.json',dict(disk=result,helper=sha(helper),zip=expected['zip'],member=expected['member']))
print('Windows 7-Zip test and extraction verified')
