"""Assemble a QA-only derivative from the authenticated B partition, without signing."""
import argparse
import os
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess

scripts = Path(__file__).resolve().parent
gate = runpy.run_path(str(scripts/'check-1312-r2-dpkg-backup.py'))
support = runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))
def publish_outputs(folder, out, version):
    artifacts = folder/'artifacts'
    for p in [folder/'preview.qcow2',artifacts/'preview.squashfs']:
        p.chmod(0o400)
    if version in ('1.3.13', '1.3.14', '1.3.15', '1.3.16'):
        for name in ('construction.raucb','update-manifest.raucm'):
            (artifacts/name).chmod(0o400)
        # Publish references only after completing the builder's checks.
        for name, target in [('root.squashfs','preview.squashfs'),('construction.raucb','construction.raucb')]:
            (out.parent/name).symlink_to(artifacts/target)
        shutil.copyfile(artifacts/'update-manifest.raucm',out.parent/'update-manifest.raucm')


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('arch', choices=['amd64','arm64'])
parser.add_argument('label')
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--android-installer', action='store_true')
mode.add_argument('--android-registration', action='store_true')
mode.add_argument('--full-personal', action='store_true', help='Build the Files 1.3.14 candidate')
mode.add_argument('--candidate', action='store_true', help='Build the 1.3.13 update candidate')
args = parser.parse_args()
arch, label = args.arch, args.label
os.umask(0o077)
if args.android_registration or args.android_installer:
    candidate = runpy.run_path(str(scripts/('android-installer-candidate.py' if args.android_installer else 'android-registration-candidate.py')))
    bulk, reports, version = (candidate[k] for k in ('bulk','reports','version'))
    source, expected = candidate['source_info'](arch)
elif args.full_personal:
    personal = runpy.run_path(str(scripts/'check-1313-full-personal.py'))
    expected = personal['boots']['verified_source'](arch)[0]['partition_sha256']
    bulk = personal['bulk'].parent/'ZunoOS-full-personal-1314-r1'
    reports = personal['reports'].parents[1]/'full-personal-1314-r1'
    source = personal['bulk']/arch/'fixture.qcow2'
    version = '1.3.14'
else:
    expected = gate['session']['authenticated_slot_b_digest'](arch)
    bulk, reports = gate['candidate_paths']() if args.candidate else (gate['bulk'], gate['reports'])
    source = gate['pressure']['bulk']/arch/'fixture-1.qcow2'
    version = '1.3.13' if args.candidate else '1.3.12'
folder = bulk/arch/label
out = reports/arch/label
folder.mkdir(parents=True)
out.mkdir(parents=True)
assert source.is_file() and not source.stat().st_mode & 0o222
builder = support['builder']
for image,name in [(source,'preview'),(builder['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2','compiler')]:
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',image,folder/(name+'.qcow2')],check=True)
inputs = folder/'inputs'
if args.android_installer:
    inputs.mkdir()
    shutil.copyfile(scripts.parent/'config/app-profiles/android-app',inputs/'android-app')
elif args.android_registration:
    inputs.mkdir()
    for name in ('android-app','start-android-settings'):
        shutil.copyfile(scripts.parent/'config/app-profiles'/name,inputs/name)
elif args.full_personal:
    inputs.mkdir()
    shell = personal['bulk']/arch/'shell-fix/artifacts/zuno-shell'
    pins = {'amd64': '43bf614029a11eee67637a3f37104cb3074109988cb9227b4fa5bc79a269f1cc',
            'arm64': '3b631d7367580c18f3685ff079401c3b7c45de2c6a6ad5d5a1ee4b4c8ac19411'}
    shutil.copyfile(shell, inputs/'zuno-shell')
    personal['require'](personal['release']['sha'](inputs/'zuno-shell') == pins[arch], 'Qualified shell digest')
else:
    shutil.copytree(scripts.parent/'packaging/dpkg-backup',inputs)
shutil.copyfile(scripts/'build-dpkg-backup-preview.sh',inputs/'build.sh')
if args.candidate or args.full_personal or args.android_registration or args.android_installer:
    shutil.copyfile(scripts/'pack-dpkg-backup-update.sh',inputs/'pack.sh')
artifacts = folder/'artifacts'
artifacts.mkdir()
log = out/'assembly.log'
qemu_args = ['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-smp','3','-m','3072','-nic','none',
        '-monitor','none','-nographic','-kernel',builder['work']/'m3-builder-vmlinuz','-initrd',builder['work']/'m3-builder-initrd.img',
        '-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
        '-drive',f'file={folder}/compiler.qcow2,format=qcow2,if=none,id=compiler','-device','virtio-blk-pci,drive=compiler,bootindex=1',
        '-drive',f'file={folder}/preview.qcow2,format=qcow2,if=none,id=os','-device','virtio-blk-pci,drive=os,serial=dpkg-preview',
        '-virtfs',f'local,path={inputs},mount_tag=input,security_model=none,readonly=on',
        '-virtfs',f'local,path={artifacts},mount_tag=out,security_model=none']
def build(g):
    support['until'](g,log,b'root@',180)
    support['send'](g,"stty -echo; echo DPKG_''BUILDER_READY")
    support['until'](g,log,b'DPKG_BUILDER_READY',30)
    cmd = ('mount -t proc proc /proc; mount -t sysfs sysfs /sys; '
           'mountpoint -q /dev || mount -t devtmpfs dev /dev; mkdir -p /input /out; '
           'mount -t 9p -o trans=virtio,ro input /input; mount -t 9p -o trans=virtio out /out; '
           'modprobe loop; bash /input/build.sh '+expected+' '+arch+' '+version)
    support['send'](g,'bash -ec '+shlex.quote(cmd)+' && echo ASSEMBLY_OK || echo ASSEMBLY_FAILED_$?')
    support['until'](g,log,b'ASSEMBLY_OK',1200)
    support['send'](g,'sync; poweroff -f')
    if g.wait(timeout=60): raise RuntimeError('Builder exit')
support['session'](qemu_args,log,build)
publish_outputs(folder, out, version)
print(arch, version, 'built',flush=True)
