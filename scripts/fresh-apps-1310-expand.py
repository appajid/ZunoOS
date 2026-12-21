"""Expand a private QEMU copy and seed installers into the new user's Files folder."""
from pathlib import Path
import argparse,json,os,re,runpy,shutil,subprocess,tempfile
scripts=Path(__file__).resolve().parent
h=runpy.run_path(str(scripts/'fresh-apps-1310-provision.py'))
vm=runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))
builder=vm['builder']

def run(arch,attempt):
    os.umask(0o077)
    folder=h['bulk']/arch
    proof=json.loads((h['report']/arch/'provision-r2/verification.json').read_bytes())
    source=folder/'fresh.raw'
    sha=h['h']['digest']
    if sha(source)!=proof['fresh_disk_sha256']:raise ValueError('Fresh installation changed')
    out=h['report']/arch/f'capacity-{attempt}'
    out.mkdir()
    copy=folder/f'capacity-{attempt}.qcow2'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','raw','-b',source,copy],check=True)
    subprocess.run(['qemu-img','resize','-q','-f','qcow2',copy,'+6G'],check=True)
    log=out/'capacity.log'
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        tmp=Path(tmp)
        helper=tmp/'helper.qcow2'
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',builder['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2',helper],check=True)
        media=tmp/'files'
        media.mkdir()
        build=h['h']['build']
        apk=build/'desktop-app-integration-r1/third-party-apk-r1/media/Notepad-3.0.6.apk'
        inputs=[(apk,'9184fd374c00d5b1246d0073750e13a9fd759c68fe8e4ba1b73be0c5d2e9b2d0')]
        if arch=='amd64':
            inputs.append((build/'guided-7zip-r1/fixtures/7z2606-x64.exe',json.loads((h['repo']/'config/windows/app.lock.json').read_bytes())['sha256']))
        for path,expected in inputs:
            shutil.copyfile(path,media/path.name)
            if sha(media/path.name)!=expected:raise ValueError('Installer digest')
        shutil.copyfile(scripts/'fresh-apps-capacity.sh',media/'capacity.sh')
        cmd=['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-m','1536','-smp','2','-nic','none','-monitor','none','-nographic',
             '-kernel',builder['work']/'m3-builder-vmlinuz','-initrd',builder['work']/'m3-builder-initrd.img','-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
             '-drive',f'file={helper},format=qcow2,if=none,id=helper','-device','virtio-blk-pci,drive=helper,bootindex=1','-drive',f'file={copy},format=qcow2,if=none,id=apps','-device','virtio-blk-pci,drive=apps,serial=zuno-app-copy',
             '-virtfs',f'local,path={media},mount_tag=files,security_model=none,readonly=on']
        keys=json.loads((h['repo']/'config/c2-credentials.local.json').read_bytes())[arch]
        def action(g):
            wait=lambda tag,timeout:vm['until'](g,log,tag.encode(),timeout)
            send=lambda command:vm['send'](g,command)
            wait('root@',100)
            send("stty -echo; echo SECURE_''READY")
            wait('SECURE_READY',15)
            send('mount -t proc proc /proc; mount -t sysfs sysfs /sys; mount -t devtmpfs dev /dev; mkdir /fixtures; mount -t 9p -o ro,trans=virtio files /fixtures && bash /fixtures/capacity.sh && echo CAPACITY_DONE || echo ASSEMBLY_FAILED_$?')
            wait('CAPACITY_UNLOCK',120)
            send(keys['disk'])
            wait('CAPACITY_DONE',240)
            send('sync; /sbin/poweroff -f')
            g.wait(timeout=30)
        vm['session'](cmd,log,action)
        h['previous']['credentials_absent'](log,keys)
    available,part=re.search(rb'available_kib=(\d+) partition_bytes=(\d+)',log.read_bytes()).groups()
    if int(available)<5*1024**2:raise ValueError('Insufficient usable capacity')
    copy.chmod(0o400)
    (out/'verified.json').write_text(json.dumps(dict(architecture=arch,base_sha256=proof['fresh_disk_sha256'],available_kib=int(available),partition_bytes=int(part),image=str(copy),overlay_sha256=sha(copy),serial_sha256=sha(log)),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=['arm64','amd64'])
    p.add_argument('attempt',type=int)
    run(**vars(p.parse_args()))
