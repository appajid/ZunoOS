"""Build an unsigned F6 development child and optional pack in an isolated guest."""
from pathlib import Path
import hashlib, json, os, runpy, shlex, shutil, subprocess, sys
scripts=Path(__file__).resolve().parent
os.umask(0o077)
def need(ok):
    if not ok: raise RuntimeError('F6 input or output mismatch')
def sha(path):
    with path.open('rb') as fp: return hashlib.file_digest(fp,'sha256').hexdigest()
support=runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))
builder=support['builder']
bulk=Path('/Volumes/Seagate/ZunoOS-f6-r1')
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f6-r1')
need(bulk.parent.is_mount() and reports.parents[2].is_mount() and sys.argv[1].isdigit())
label='build-'+sys.argv[1]
folder=bulk/label
out=reports/label
source=bulk.parent/'ZunoOS-1316-r1-pressure/arm64/fixture-1.qcow2'
src=bulk.parent/'ZunoOS-fex-wine-r1'
expected='eef45980d5168d2cc976de6a1c9d066f04a89c4bb677dfff5d66b9dfcc8e5b67'
need(sha(source)=='59f6ab6cc13102f9620ce78a6221e654092595f1d5e2b7ebdf9341f28670ebff' and not source.stat().st_mode & 0o222)
prior=reports.parent/'f5-r1'
need(sha(prior/'SHA256SUMS')=='28a1db4cdba93f4506aea7e2755d1d30beae546b00893efa84cd5d83b1a411ed')
subprocess.run(['shasum','-a','256','-c','SHA256SUMS'],cwd=prior,stdout=subprocess.DEVNULL,check=True)
pins=json.loads((prior/'arm64/keep-4/result.json').read_bytes())['inputs']
need(sha(src/'windows.squashfs')=='6faf9c22b8645231f389c0c7b919b9a4184cc155cd23d155f5aa02b4642d4e96')
need(sha(src/'root.squashfs')=='c47e2aef841f7ff4ca6aed10e41e6deb976a176739b598315c27ddf99c199317')
folder.mkdir(parents=True)
out.mkdir(parents=True)
inputs=folder/'inputs'
inputs.mkdir()
for name in ('FEX','FEXServer','zram.ko','wineserver64','libs.sh','compact.sh','fex-windows@.service','windows-desktop','zuno-shell','zuno-controls'):
    shutil.copyfile(bulk.parent/'ZunoOS-f5-r1/payload'/name,inputs/name)
    need(sha(inputs/name)==pins[name])
for name in ('runtime','zuno-fex.service','build.sh'):
    shutil.copyfile(scripts/'f6'/name,inputs/name)
(out/'inputs.json').write_text(json.dumps({f.name:sha(f) for f in sorted(inputs.iterdir())},indent=2))
for image,name in [(source,'preview'),(builder['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2','compiler')]:
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',image,folder/(name+'.qcow2')],check=True)
artifacts = folder/'artifacts'
artifacts.mkdir()
log = out/'assembly.log'
qemu_args = ['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-smp','3','-m','3072','-nic','none',
        '-monitor','none','-nographic','-kernel',builder['work']/'m3-builder-vmlinuz','-initrd',builder['work']/'m3-builder-initrd.img',
        '-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
        '-drive',f'file={folder}/compiler.qcow2,format=qcow2,if=none,id=compiler','-device','virtio-blk-pci,drive=compiler,bootindex=1',
        '-drive',f'file={folder}/preview.qcow2,format=qcow2,if=none,id=os','-device','virtio-blk-pci,drive=os,serial=f6-preview',
        '-virtfs',f'local,path={inputs},mount_tag=input,security_model=none,readonly=on',
        '-virtfs',f'local,path={artifacts},mount_tag=out,security_model=none']
for name in ('windows','root'):
    qemu_args.extend(['-drive',f'file={src}/{name}.squashfs,format=raw,if=none,id={name},readonly=on','-device',f'virtio-blk-pci,drive={name}'])
def build(g):
    support['until'](g,log,b'root@',180)
    support['send'](g,"stty -echo; echo DPKG_''BUILDER_READY")
    support['until'](g,log,b'DPKG_BUILDER_READY',30)
    cmd = ('mount -t proc proc /proc; mount -t sysfs sysfs /sys; '
           'mountpoint -q /dev || mount -t devtmpfs dev /dev; mkdir -p /input /out; '
           'mount -t 9p -o trans=virtio,ro input /input; mount -t 9p -o trans=virtio out /out; '
           'modprobe loop; bash /input/build.sh '+expected)
    support['send'](g,'bash -ec '+shlex.quote(cmd)+' && echo ASSEMBLY_OK || echo ASSEMBLY_FAILED_$?')
    support['until'](g,log,b'ASSEMBLY_OK',1200)
    support['send'](g,'sync; poweroff -f')
    if g.wait(timeout=60): raise RuntimeError('Builder exit')
support['session'](qemu_args,log,build)
disk=folder/'preview.qcow2'
subprocess.run(['qemu-img','check','-q',disk],check=True)
disk.chmod(0o400)
data={}
for f in sorted(artifacts.glob('*.squashfs')):
    f.chmod(0o400)
    data[f.name]=dict(bytes=f.stat().st_size,sha256=sha(f))
    need(data[f.name]['sha256'] in log.read_text(errors='replace'))
need(len(data)==2)
data['preview.qcow2']=dict(sha256=sha(disk))
(out/'artifacts.json').write_text(json.dumps(data,indent=2))
print(data)
