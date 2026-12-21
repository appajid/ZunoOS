"""Repack the unsigned template on new Seagate files. Preserve the old CMS for a refusal test."""
from core06_r3 import *
need(arch in arches,'architecture')
stage=prior_job('stage','both')[1]['inputs'][arch]
source=r2/media(arch)
root,v=root_for(arch)
need(stable(source)==stage['parent'] and stable(root)==stage['root'],'staged inputs')
work.mkdir()
dest=work/'rescue-awaiting-signature.img'
with dest.open('xb') as w:
    parent=measure(source,w)
need(parent['sha256']==stage['rescue'] and not dest.samefile(source),'source digest')
copy=work/'qualified-A.squashfs'
with root.open('rb') as f,copy.open('xb') as w:
    shutil.copyfileobj(f,w,2**20)
need(sha(copy)==v['A']['prefix_sha256'] and copy.stat().st_size%4096==0 and
     copy.stat().st_size<2**30 and not copy.samefile(root),'root copy')
old=refs[arch]['rescue']
baseline=result('picker')['initial_A']
need(baseline['offset']==v['A']['offset'] and baseline['bytes']==v['A']['bytes']==2**30,'layout')
params=dict(ARCH=arch,SIZE=copy.stat().st_size,ROOT=v['A']['prefix_sha256'],FULL=v['A']['partition_sha256'],
            OLD=old['template_sha256'],CMS=old['cms_sha256'],BINDER=old['binding_tool_sha256'],INIT=old['initrd_sha256'],
            OFFSET=baseline['offset'],BASE=baseline['partition_sha256'],WORKER=v['tool']['hash'])
cmd=(scripts/'core06-r3-template.sh').read_text()
for k,val in params.items():
    cmd=cmd.replace('@'+k+'@',str(val))
need(not re.search('@[A-Z]+@',cmd),'unresolved build input')
print(arch,'parent authenticated, installing qualified root',params['ROOT'],flush=True)
log=out/'assembly.log'
t=assemble(cmd,[(dest,'raw','r3-'+arch),(copy,'raw','r3-qualified')],log)
for name in ('C2ROOT','C2PAYLOAD'):strict_fsck(t,name)
need('OUTSIDE_A_VERIFIED' in t and 'R3_TEMPLATE_COMPLETE' in t and not re.search(
    'EXT4-fs error|I/O error|fsck exited|File system check failed|UNCORRECTED|FAILED_LINE_|SQUASHFS error',t),'assembly health')
pin,=re.findall(r'(?m)^R3_TEMPLATE=([0-9a-f]{64})$',t)
before,after=re.findall(r'(?m)^([0-9a-f]{64})  (?:before|after)$',t)
need(before==after and pin!=old['template_sha256'],'template change')
dest.chmod(0o400)
copy.chmod(0o400)
built=measure(dest)
need(built['before_root']==parent['before_root'] and all(built[k]!=parent[k] for k in ('root','after_root','sha256')),'image bounds')
need(stable(source)==stage['parent'] and stable(root)==stage['root'],'originals unchanged')
payload=f'ZUNO_RESCUE_PIN_V1\n{arch} {pin}\n'
write(out/'rescue-template-pin.txt',payload)
finish(template=pin,pin=digest(payload.encode()),file=str(dest),stamp=stable(dest),media=built,prior=parent['sha256'],
       root_sha256=params['ROOT'],partition=params['FULL'],worker=params['WORKER'],previous_pin=old['signed_pin_sha256'],
       old_cms=params['CMS'],inventory=before,assembly=sha(log),checks=['C2ROOT','C2PAYLOAD'])
print('PASS',arch,'new template',pin,'awaiting offline rescue signature')
