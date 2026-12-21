"""Build an unsigned F16 development child in an isolated guest."""
from pathlib import Path
import hashlib, json, os, runpy, shlex, shutil, subprocess, sys
scripts=Path(__file__).resolve().parent
os.umask(0o077)
def need(ok):
    if not ok: raise RuntimeError('F16 input or output mismatch')
def sha(path):
    with path.open('rb') as fp: return hashlib.file_digest(fp,'sha256').hexdigest()
support=runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))
builder=support['builder']
bulk=Path('/Volumes/Seagate/ZunoOS-f16-r1')
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f16-r1')
need(bulk.parent.is_mount() and reports.parents[2].is_mount() and sys.argv[1].isdigit())
label='build-'+sys.argv[1]
folder=bulk/label
out=reports/label
source=bulk.parent/'ZunoOS-f15-r1/arm64/keep-cold-2.qcow2'
expected='f6fd2c2eca8871348967a9ab9035852bc2b6d29cd54a2b8f1c13258f92b115e2'
prior=reports.parent/'f15-r1'
need(sha(prior/'SHA256SUMS')=='c3ce28f8e28d076a7e97d46eac8e97b75bf2dbd0d0cd0bb4004f70a3c70c4965')
subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=prior,check=True)
need(sha(source)==json.loads((prior/'arm64/keep-cold-2/result.json').read_bytes())['disk'] and not source.stat().st_mode & 0o222)
need(not bulk.is_symlink() and not reports.is_symlink())
need(json.loads((prior/'arm64/keep-cold-2/result.json').read_bytes())['disk']=='7f42f7c09b757861512d93560aff2c1918882bd7ef263ff6afa988f57933a003')
from f15_common import last
need(source==last('keep','cold'))
folder.mkdir(parents=True)
out.mkdir(parents=True)
inputs=folder/'inputs'
inputs.mkdir()
shutil.copyfile(scripts/'f16/build.sh',inputs/'build.sh')
shutil.copyfile(scripts/'pack-dpkg-backup-update.sh',inputs/'pack.sh')
(out/'inputs.json').write_text(json.dumps({str(f.relative_to(inputs)):sha(f) for f in sorted(inputs.rglob('*')) if f.is_file()},indent=2))
for image,name in [(source,'preview'),(builder['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2','compiler')]:
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',image,folder/(name+'.qcow2')],check=True)
artifacts = folder/'artifacts'
artifacts.mkdir()
log = out/'assembly.log'
qemu_args = ['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-smp','3','-m','3072','-nic','none',
        '-monitor','none','-nographic','-kernel',builder['work']/'m3-builder-vmlinuz','-initrd',builder['work']/'m3-builder-initrd.img',
        '-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
        '-drive',f'file={folder}/compiler.qcow2,format=qcow2,if=none,id=compiler','-device','virtio-blk-pci,drive=compiler,bootindex=1',
        '-drive',f'file={folder}/preview.qcow2,format=qcow2,if=none,id=os','-device','virtio-blk-pci,drive=os,serial=f16-preview',
        '-virtfs',f'local,path={inputs},mount_tag=input,security_model=none,readonly=on',
        '-virtfs',f'local,path={artifacts},mount_tag=out,security_model=none']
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
need(len(data)==1)
for name in ('construction.raucb','update-manifest.raucm'):
    f=artifacts/name
    f.chmod(0o400)
    data[name]=dict(bytes=f.stat().st_size,sha256=sha(f))
shutil.copyfile(artifacts/'update-manifest.raucm',out/'update-manifest.raucm')
data['preview.qcow2']=dict(sha256=sha(disk))
(out/'artifacts.json').write_text(json.dumps(data,indent=2))
print(data)
