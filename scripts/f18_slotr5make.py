"""Rebuild from an authenticated copy. Replace only the rescue's installer."""
from core06_r5 import *
from f18_vm import assemble
import gzip
need(arch in arches and shutil.disk_usage(sea).free>40*2**30,'space')
tool=binary(arch)
spec=records[arch]['rescue']
src=r4/media(arch)
initial=stable(src)
proof=audit5['tests'][arch]
dest=work/media(arch)
dest.parent.mkdir(parents=True)
with dest.open('xb') as w:before=measure(src,w)
need(before['sha256']==inputs4[media(arch)]==spec['sealed_installer_sha256'] and initial==stable(src),'signed base')
payload=tool.read_bytes()
drive=work/'installer.raw'
with drive.open('xb') as w:w.write(payload+b'\0'*(-len(payload)%512))
params=dict(ARCH=arch,SIZE=len(payload),HASH=digest(payload),OLD=proof['original_bytes'],CMS=spec['cms_sha256'],
            TEMPLATE=spec['template_sha256'],BINDER=spec['binding_tool_sha256'])
need(params['HASH']==proof['binary'],'accepted installer')
script=scripts/'core06-r5-assemble.sh'
cmd=script.read_text()
for k,v in params.items():cmd=cmd.replace('@'+k+'@',str(v))
need(not re.search('@[A-Z]+@',cmd),'assembly recipe')
print(arch,'authenticated input copied, applying installer',params['HASH'])
log=out/'assembly.log'
t=assemble('echo '+base64.b64encode(gzip.compress(cmd.encode())).decode()+' | base64 -d | gzip -dc | bash',
          [(dest,'raw','r5-'+arch),(drive,'raw','r5-installer')],log)
for label in ('C2ROOT','C2PAYLOAD'):strict_fsck(t,label)
need('R5_ASSEMBLY_COMPLETE' in t and not re.search('EXT4-fs error|I/O error|fsck exited|File system check failed|UNCORRECTED|FAILED_LINE_',t),'assembly')
a,b=re.findall(r'(?m)^([0-9a-f]{64})  (?:before|after)$',t)
old,=re.findall(r'(?m)^R5_OLD=([0-9a-f]{64})$',t)
need(a==b and old!=params['HASH'],'only installer changed')
dest.chmod(0o400)
after=measure(dest)
need(all(after[k]==before[k] for k in ('before_root','after_root','bytes')) and after['root']!=before['root']
     and after['sha256']!=before['sha256'] and stable(src)==initial,'partition bounds')
finish5(file=str(dest),stamp=stable(dest),media=after,original=before,assembly=sha(log),inventory=a,
        binary=params['HASH'],previous_binary=old,bytes=len(payload),template=spec['template_sha256'],
        recipe=sha(script),filesystems=['C2ROOT','C2PAYLOAD'])
print('PASS',arch,after['sha256'])
