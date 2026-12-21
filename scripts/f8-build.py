"""Build an unsigned F8 development child in an isolated guest."""
from pathlib import Path
import hashlib, json, os, runpy, shlex, shutil, subprocess, sys
scripts=Path(__file__).resolve().parent
os.umask(0o077)
def need(ok):
    if not ok: raise RuntimeError('F8 input or output mismatch')
def sha(path):
    with path.open('rb') as fp: return hashlib.file_digest(fp,'sha256').hexdigest()
support=runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))
builder=support['builder']
bulk=Path('/Volumes/Seagate/ZunoOS-f8-r1')
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f8-r1')
need(bulk.parent.is_mount() and reports.parents[2].is_mount() and sys.argv[1].isdigit())
label='build-'+sys.argv[1]
folder=bulk/label
out=reports/label
source=bulk.parent/'ZunoOS-f7-r1/arm64/normal-1.qcow2'
expected='98830a59a2bf8ec107fc65168fe2bc5be1c7b521572b7caf44108c17db512fa0'
prior=reports.parent/'f7-r1'
need(sha(prior/'SHA256SUMS')=='7e5d26d723db4ecab15c9b9374d94e84f926a9f937c68d4dc4d211fe875d8761')
subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=prior,check=True)
need(sha(source)==json.loads((prior/'arm64/normal-1/result.json').read_bytes())['disk'] and not source.stat().st_mode & 0o222)
folder.mkdir(parents=True)
out.mkdir(parents=True)
inputs=folder/'inputs'
inputs.mkdir()
shutil.copyfile(scripts/'f8/build.sh',inputs/'build.sh')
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
        '-drive',f'file={folder}/preview.qcow2,format=qcow2,if=none,id=os','-device','virtio-blk-pci,drive=os,serial=f8-preview',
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
