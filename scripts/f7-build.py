"""Build an unsigned F7 development child in an isolated guest."""
from pathlib import Path
import hashlib, json, os, runpy, shlex, shutil, subprocess, sys
scripts=Path(__file__).resolve().parent
os.umask(0o077)
def need(ok):
    if not ok: raise RuntimeError('F7 input or output mismatch')
def sha(path):
    with path.open('rb') as fp: return hashlib.file_digest(fp,'sha256').hexdigest()
support=runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))
builder=support['builder']
bulk=Path('/Volumes/Seagate/ZunoOS-f7-r1')
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f7-r1')
need(bulk.parent.is_mount() and reports.parents[2].is_mount() and sys.argv[1].isdigit())
label='build-'+sys.argv[1]
folder=bulk/label
out=reports/label
source=bulk.parent/'ZunoOS-f6-r1/build-1/preview.qcow2'
expected='64cd8ca5f492bc540c8b7ae953197ccad10bad983b517505678b79e411e7e079'
need(sha(source)=='3790baa39a00d6a0d28b309e6f393df4fad6f559b0935830d4f25042587d16e8' and not source.stat().st_mode & 0o222)
prior=reports.parent/'f6-r1'
need(sha(prior/'SHA256SUMS')=='493e0e9b12caad6eccc625bc1034ada839253bb3bfb48aa1e949f803148bc71f')
folder.mkdir(parents=True)
out.mkdir(parents=True)
inputs=folder/'inputs'
inputs.mkdir()
for name in ('controls','hardware-native'):
    shutil.copytree(scripts.parent/name,inputs/name,ignore=shutil.ignore_patterns('target','.DS_Store'))
for name in ('manage','zuno-fex-manage@.service','build.sh'):
    shutil.copyfile(scripts/'f7'/name,inputs/name)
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
        '-drive',f'file={folder}/preview.qcow2,format=qcow2,if=none,id=os','-device','virtio-blk-pci,drive=os,serial=f7-preview',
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
data['preview.qcow2']=dict(sha256=sha(disk))
(out/'artifacts.json').write_text(json.dumps(data,indent=2))
print(data)
