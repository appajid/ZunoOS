"""Rebuild from signed R3 using only the measured kernel and guard initrd."""
from core06_r4 import *
import gzip
need(arch in arches,'architecture')
old=refs[arch]['rescue']
gb,g=inputs('build',arch)
need(g==lab['records'][arch]['build'] and g['assembly']==sha(gb/'assembly.log'),'qualified inputs')
t=(gb/'assembly.log').read_text(errors='replace')
def recorded(path):
    pin,=re.findall(r'(?m)^([0-9a-f]{64})  '+re.escape(path)+r'$',t)
    return pin
params=dict(ARCH=arch,FULL=ref['A'],OLD=old['template_sha256'],CMS=old['cms_sha256'],
            BINDER=old['binding_tool_sha256'],INIT=old['initrd_sha256'],KERNEL=recorded('boot/zuno-guard-kernel'),
            IR=recorded('boot/zuno-guard-initrd'),CFG=recorded('boot/grub/grub.cfg'))
trial=overlay(source,folder/'trial.qcow2')
donor=overlay(tested_base(),folder/'donor.qcow2')
dest=work/'rescue-awaiting-signature.img'
parent=r3/media(arch)
original=stable(parent)
with dest.open('xb') as w:
    before=measure(parent,w)
need(before['sha256']==baseline['assets'][media(arch)]==old['sealed_installer_sha256'],'authenticated installer')
print(arch,'source matched, assembling')
script=scripts/'core06-r4-template.sh'
cmd=script.read_text()
for k,val in params.items():cmd=cmd.replace('@'+k+'@',str(val))
need(not re.search('@[A-Z]+@',cmd),'unresolved build input')
log=out/'assembly.log'
t=assemble('echo '+base64.b64encode(gzip.compress(cmd.encode())).decode()+' | base64 -d | gzip -dc | bash',
           [(dest,'raw','r4-'+arch),(donor,'qcow2','r4-guard'),(trial,'qcow2','r4-trial')],log)
for label in ('ZUNOBOOT','C2ROOT','C2PAYLOAD'):strict_fsck(t,label)
trace(log,['R4_TRIAL_READY','OUTSIDE_BOOT_VERIFIED','R4_TEMPLATE_COMPLETE'])
need(not re.search('EXT4-fs error|I/O error|fsck exited|File system check failed|UNCORRECTED|FAILED_LINE_|SQUASHFS error',t),'health')
pin,=re.findall(r'(?m)^R4_TEMPLATE=([0-9a-f]{64})$',t)
a,b=re.findall(r'(?m)^([0-9a-f]{64})  (?:before|after)$',t)
need(a==b and pin!=params['OLD'],'template')
used,capacity=map(int,re.search(r'ZUNOBOOT: .*?, (\d+)/(\d+) blocks',t).groups())
previous=lab['records'][arch]['boot_blocks']
need(capacity==previous['total'] and used<capacity*.65 and (arch!='arm64' or used<previous['used']),'space')
kernel,initrd,cfg=re.findall(r'(?m)^([0-9a-f]{64})  boot/(?:zuno-guard-kernel|zuno-guard-initrd|grub/grub.cfg)$',t)
need(initrd==params['IR'] and (kernel==params['KERNEL'])==(arch=='amd64'),'kernel and initrd')
for path in (dest,trial,donor):path.chmod(0o400)
lineage(trial,source)
lineage(donor,tested_base())
built=measure(dest)
need(built['before_root']==before['before_root'] and all(built[k]!=before[k] for k in ('root','after_root','sha256')),'bounds')
need(stable(parent)==original,'original preserved')
payload=f'ZUNO_RESCUE_PIN_V1\n{arch} {pin}\n'
write(out/'rescue-template-pin.txt',payload)
finish(template=pin,pin=digest(payload.encode()),file=str(dest),stamp=stable(dest),media=built,prior=before['sha256'],
       partition=ref['A'],worker=old['updater_sha256'],previous_pin=old['signed_pin_sha256'],old_cms=params['CMS'],
       inventory=a,assembly=sha(log),trial=stable(trial),recipe=sha(script),guard=g['guard'],kernel=kernel,initrd=initrd,
       cfg=cfg,previous=previous['used'],used=used,capacity=capacity,sizes=list(map(int,re.findall(r'R4_SIZE (\d+)',t))))
print('PASS',arch,'boot blocks',used,capacity,'template',pin)
