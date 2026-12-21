"""Cold boot each freshly repacked raw installer and exercise the real rescue console."""
from core06_r2 import *
from f18_vm import strict_fsck
b=result('make')
img=Path(b['file'])
need(stamp(img)==b['stamp'] and not img.stat().st_mode&0o222 and img.resolve()==img,'built file')
inv,assets=parent_info()
pin=inv[arch]['rescue']
expected=pin['signed_pin_sha256']
doc=(base/'first-picker-1312-r1'/arch/'rescue-template-pin.txt').read_bytes()
need(digest(doc)==expected and doc.startswith(b'ZUNO_RESCUE_PIN_V1\n'),'signed rescue document')
raw_pin=digest(doc.split(b'\n',1)[1])
guide=sha(release/'docs/Rescue-operator.txt')
need(guide==assets['docs/Rescue-operator.txt'],'guide')
support=runpy.run_path(str(scripts/'storage-profile-rescue.py'))
log=out/'rescue.log'
with tempfile.TemporaryDirectory(dir=scratch) as temp:
    g=support['Guest'](arch,img,log,Path(temp),[],readonly=True,prioritize_os_disk=True)
    try:
        support['prompt'](g)
        support['check'](g,'test "$(findmnt -rn -o SOURCE /)" = /dev/vda3; test "$(blkid -s LABEL -o value /dev/vda3)" = C2ROOT; '
            'for n in /dev/vda /dev/vda3 /dev/vda4; do test "$(blockdev --getro "$n")" = 1; done; '
            'test "$(findmnt -rn -o SOURCE /payload)" = /dev/vda4; '
            'for d in / /payload; do findmnt -rn -o OPTIONS "$d" | grep -Eq "(^|,)ro(,|$)"; done; '
            f'echo "{b["tool"]}  /usr/bin/zuno-rescue" | sha256sum -c; '
            'zuno-rescue-verify verify-rescue-pin; read target digest </etc/zunoos/install-source.pin; '
            f'test "$target" = {arch}; echo "{raw_pin}  /etc/zunoos/install-source.pin" | sha256sum -c; '
            f'echo "{pin["cms_sha256"]}  /etc/zunoos/install-source.pin.cms" | sha256sum -c; '
            f'echo "{b["initrd"]}  /boot/initrd.img" | sha256sum -c; '
            f'echo "{guide}  /usr/share/zunoos/rescue-operator.txt" | sha256sum -c; '
            'echo "$digest  /payload/install-template.img" | sha256sum -c; echo "TEMPLATE_DIGEST=$digest"; echo F18_RESCUE_VERIFIED',700)
        g.shutdown('poweroff -f')
    finally:g.close()
t=log.read_text(errors='replace').replace('\r','')
strict_fsck(t,'C2ROOT')
steps=['ZunoOS independent rescue','ZUNO_RESCUE_FS BEGIN device=/dev/vda3 mode=read-only','Pass 1:','Pass 5:','C2ROOT:',
       'ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','Running /scripts/local-bottom','ZUNO_RESCUE_READY arch='+arch,'ZUNO_RESCUE#',
       'RESCUE_PIN_VERIFIED arch='+arch+' sha256='+expected,'/etc/zunoos/install-source.pin: OK','/etc/zunoos/install-source.pin.cms: OK',
       '/boot/initrd.img: OK','/usr/share/zunoos/rescue-operator.txt: OK','/payload/install-template.img: OK','F18_RESCUE_VERIFIED','STEP_RC=0','reboot: Power down']
pos=0
for s in steps:pos=t.index(s,pos)+len(s)
need(not re.search(r'Kernel panic|Oops:|I/O error|File system check failed|fsck exited|ZUNO_RESCUE_FS REFUSED|EXT4-fs error|F17 simulated|UNCORRECTED',t),'invalid rescue')
need(stamp(img)==b['stamp'] and '/usr/bin/zuno-rescue: OK' in t and 'TEMPLATE_DIGEST='+pin['template_sha256'] in t,'identity')
write(out/'verified.json',dict(arch=arch,tool=b['tool'],rescue=b['sha256'],initrd=b['initrd'],console=True,read_only=True,template_pin=expected,template=re.search('TEMPLATE_DIGEST=([a-f0-9]{64})',t).group(1),log=sha(log)))
print('PASS',arch,b['sha256'])
