"""Embed only the detached CMS on a new raw disk. Verify it inside native rescue."""
from core06_r3_public import *
verified=auth()[arch]
job,b=prior_job('make',arch)
pin,sig=docs(arch)
raw=sig.read_bytes()
need(digest(raw)==verified['signature'] and b['pin']==verified['pin'],'public input')
parent=Path(b['file'])
need(parent==scratch/job.name/'rescue-awaiting-signature.img' and stable(parent)==b['stamp'],'prepared image')
dest=work/media(arch)
dest.parent.mkdir(parents=True)
with dest.open('xb') as w: original=measure(parent,w)
need(original==b['media'] and not parent.samefile(dest) and dest.resolve()==dest,'staged bytes')
print('Prepared private R3 copy',arch)
vm=runpy.run_path(str(scripts/'storage-profile-rescue.py'))
log=out/'seal.log'
with tempfile.TemporaryDirectory(dir=scratch) as tmp:
    drive=Path(tmp)/'public.cms'
    drive.write_bytes(raw+b'\0'*(-len(raw)%512))
    g=vm['Guest'](arch,dest,log,Path(tmp),vm['disk_args'](drive,'raw','public-cms',True),prioritize_os_disk=True)
    try:
        vm['prompt'](g)
        vm['check'](g,'test "$(cat /sys/block/vdb/serial)" = public-cms; test "$(blockdev --getro /dev/vdb)" = 1; '
            'test "$(findmnt -no SOURCE /)" = /dev/vda3; test "$(findmnt -no SOURCE /payload)" = /dev/vda4; '
            'cd /etc/zunoos; test ! -L install-source.pin.cms; '
            f'echo "{b["old_cms"]}  install-source.pin.cms" | sha256sum -c; '
            f'head -c {len(raw)} /dev/vdb >/run/new.cms; echo "{verified["signature"]}  /run/new.cms" | sha256sum -c; '
            'blockdev --setrw /dev/vda3; mount -o remount,rw /; cat /run/new.cms >install-source.pin.cms; sync; '
            'mount -o remount,ro /; cmp /run/new.cms install-source.pin.cms; zuno-rescue-verify verify-rescue-pin; '
            f'echo "{refs[arch]["rescue"]["binding_tool_sha256"]}  /usr/bin/zuno-rescue" | sha256sum -c; '
            f'echo "{b["template"]}  /payload/install-template.img" | sha256sum -c',800)
        g.shutdown('poweroff -f')
    finally:g.close()
t=trace(log,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,
             'install-source.pin.cms: OK','/run/new.cms: OK','RESCUE_PIN_VERIFIED arch='+arch+' sha256='+b['pin'],
             '/usr/bin/zuno-rescue: OK','/payload/install-template.img: OK','STEP_RC=0','reboot: Power down'])
strict_fsck(t,'C2ROOT')
need('ZUNO_TRUST REFUSED' not in t and stable(parent)==b['stamp'],'seal health')
dest.chmod(0o400)
sealed=measure(dest)
need(all(sealed[k]==original[k] for k in ('before_root','after_root','bytes')) and sealed['root']!=original['root'],'root bounds')
u=work/update(arch)
with (r2/update(arch)).open('rb') as src,u.open('xb') as dst:shutil.copyfileobj(src,dst,2**20)
u.chmod(0o400)
need(sha(u)==assets[update(arch)] and stable(r2/update(arch))==prior_job('stage','both')[1]['inputs'][arch]['bundle'],'indexed update')
finish(request=request_id,signer=verified,file=str(dest),sealed=sealed,stamp=stable(dest),bundle=assets[update(arch)],
       update_stamp=stable(u),build=job.name,worker=b['worker'],partition=b['partition'],log=sha(log))
print('PASS',arch,'guest verified new rescue signature and template',sealed['sha256'])
