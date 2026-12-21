"""Create a new archive or test and extract it after a cold boot."""
import re,hashlib,base64,runpy,sys,time
from f12_common import (scripts,bulk,hd,disks,logs,need,read,save,frozen,disk_check,
                        rescue,sha,source,fm,last,pin,exe_pin)
pressure=runpy.run_path(str(scripts/'check-1312-r2-pressure.py'))
desktop=pressure['session']['desktop']
mode,attempt=sys.argv[1:]
need(mode in ('create','extract') and attempt.isdigit(),'mode and attempt')
parent,_=last('guided' if mode=='create' else 'cold')
phase=mode+'-'+attempt
member=hashlib.sha256(b'F6 7-Zip on ARM64\r\nSaved across cold boots\r\n').hexdigest()
result={}
fixture=phase+'-fixture'
out=logs/phase
helper=scripts/'f6/archive-test.sh'
need(sha(helper)=='6a04822ed5725ecef660785d8d821f9f67257ce3d3e106f3e800c5844af5894c','qualified CLI helper')
script=base64.b64encode(helper.read_bytes()).decode()
def checked(image):
    need(image==rescue and not image.stat().st_mode&0o222,'rescue path')
    digest=sha(image)
    need(digest==source['rescue'],'rescue hash')
    return digest
pressure['prepare']('arm64',disks,logs/fixture,parent,dict(package=rescue.parents[2],sha=checked))
disk_check(disks/(fixture+'.qcow2'),parent)
print('Independent child prepared')
def command(g,cmd):
    g.offset=g.log.stat().st_size
    marker=f'F12_DONE_{time.monotonic_ns()}'
    g.send(f'(set -e; {cmd}); echo F12_EXIT=$?; echo {marker}')
    trace=g.wait(marker,timeout=180).decode(errors='replace').replace(chr(13),'')
    need('F12_EXIT=0' in trace.splitlines(),'guest operation')
    return trace
def verify(ui):
    g=ui.guest
    need('-virtfs' not in g.process.args and not any('zuno-fex-' in str(s) for s in g.process.args),'local only')
    command(g,'test ! -b /dev/vdb; test -f /run/zuno-fex/ready; grep -F " /run/fex/root squashfs ro," /proc/mounts; '
              'test -f /state/zuno-windows/.installed; umask 022; echo '+script+' | base64 -d >/run/f12-test; chmod 444 /run/f12-test')
    measured=command(g,'test ! -e /run/zuno-7zip-inbox/installer.exe; cd /state; '
           'sha256sum zuno-windows/prefix/drive_c/7-Zip/7zFM.exe zuno-runtime/fex-wine.squashfs zuno-user/7z2606-x64.exe; '
           'du -sk zuno-windows/prefix; grep MemAvailable /proc/meminfo; grep /dev/zram0 /proc/swaps')
    for digest,name in ((fm,'zuno-windows/prefix/drive_c/7-Zip/7zFM.exe'),(pin,'zuno-runtime/fex-wine.squashfs'),(exe_pin,'zuno-user/7z2606-x64.exe')):
        need(digest+'  '+name in measured,name)
    result['prefix_kib']=int(re.search(r'^(\d+)\s+zuno-windows/prefix$',measured,re.M)[1])
    (out/'readback.txt').write_text(measured)
    data=command(g,'systemd-run --pipe --wait -p User=zuno-windows -p Group=65534 -p SupplementaryGroups=zuno-app '
             '-p WorkingDirectory=/state/zuno-windows -p PrivateNetwork=yes -p PrivateDevices=yes '
             '-p PrivateTmp=yes -p ProtectHome=yes -p ProtectSystem=strict -p UMask=0077 -p NoNewPrivileges=yes '
             '-p RuntimeDirectory=f12check -p ReadWritePaths=/state/zuno-windows -p MemoryHigh=384M -p MemoryMax=768M '
             '-p BindReadOnlyPaths=/run/fex/merged:/usr -p InaccessiblePaths="/state/zuno-user /state/identity /state/zuno-documents" '
             '/usr/bin/env -i HOME=/state/zuno-windows PATH=/run/fex/bin:/usr/bin:/bin XDG_RUNTIME_DIR=/run/f12check '
             'FEX_ROOTFS=/run/fex/root FEX_DISABLEL2CACHE=1 FEX_DYNAMICL1CACHE=1 WINEDEBUG=fixme-all '
             'WINEPREFIX=/state/zuno-windows/prefix WINEARCH=win64 WINEDLLOVERRIDES=mscoree,mshtml,winemenubuilder.exe=d '
             'LANG=C.UTF-8 /bin/bash /run/f12-test '+('install' if mode=='create' else 'cold'))
    (out/'archive.txt').write_text(data)
    path='journey.txt' if mode=='create' else 'verify-cold/journey.txt'
    need(data.count('Everything is Ok')==(1 if mode=='create' else 2) and 'F6_ARCHIVE_OK' in data.splitlines()
         and 'Finished with result: success' in data.splitlines() and member+'  '+path in data and fm+'  7-Zip/7zFM.exe' in data,'Windows CLI')
    result['zip']=re.search(r'([0-9a-f]{64})  work/zuno\.zip',data)[1]
    if mode=='extract':need(result['zip']==last('create')[1]['zip'],'ZIP changed')
    command(g,'test ! -e /state/zuno-windows/prefix/drive_c/journey.txt; sync; grep "^oom_kill 0$" /proc/vmstat')
desktop['exercise']('arm64','desktop',phase,fixture,'reboot',location=(bulk,hd),expected_slot='A',expected_version='1.3.17',
                    memory_mib=1024,qa_serial_setup=pressure['restore_boot'],workflow=verify)
result["disk"]=disk_check(disks/(phase+'.qcow2'),disks/(fixture+'.qcow2'))
trace=(out/'boot.log').read_text(errors='replace')
need(trace.count('GRUB_SELECT slot=')==1 and 'HEALTHY slot=A version=1.3.17' in trace and 'reboot: Power down' in trace,'stable A')
result.update(helper=sha(helper),member=member,parent=parent.name,fixture=sha(disks/(fixture+'.qcow2')))
save(out/'result.json',result)
print('PASS',phase,result)
