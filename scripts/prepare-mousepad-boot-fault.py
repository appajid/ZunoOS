"""Withhold the desktop service only on the next trial-slot kernel command line."""
import argparse
import json
from pathlib import Path
import subprocess
import time

repo=Path(__file__).resolve().parents[1]
build=(repo/'build').resolve()
workspace=repo.parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('arch',choices=('amd64','arm64'))
profile=parser.add_mutually_exclusive_group()
profile.add_argument('--desktop-136',action='store_true',help='Use the staged 1.3.6 candidate for desktop-only recovery')
profile.add_argument('--app',choices=('mousepad','net','gnumeric','drawing','geany','xarchiver'),default='mousepad')
args=parser.parse_args()
arch=args.arch
source=build/('abiword-ab-r1' if args.desktop_136 else f'{args.app}-ab-r1')/arch
staged='install' if args.app=='mousepad' and not args.desktop_136 else 'stage-update'
receipt=json.loads((source/f'{staged}-accepted.json').read_bytes())
out=build/('desktop-auto-rollback-1.3.6-r1' if args.desktop_136 else f'{args.app}-auto-rollback-r1')/arch
out.mkdir(parents=True,exist_ok=True)
image=out/'prepared.qcow2'
if image.exists(): raise FileExistsError(image)
disks=source.parent/'artifacts'/arch if args.app in ('geany','xarchiver') else source
parent=(disks/receipt['disk']).resolve(strict=True)
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,image],check=True)
image.chmod(0o600)
log=out/'prepare.log'
args=['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-m','768','-smp','2',
      '-kernel',workspace/'work/m3-builder-vmlinuz','-initrd',workspace/'work/m3-builder-initrd.img',
      '-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
      '-drive',f'file={workspace}/.zuno-active-vm/nova-builder-overlay2.qcow2,format=qcow2,if=virtio,snapshot=on',
      '-drive',f'file={image},format=qcow2,if=virtio','-nic','none','-monitor','none','-nographic',
      '-virtfs',f'local,path={repo}/scripts,mount_tag=scripts,security_model=none,readonly=on']
with log.open('xb') as stream:
    guest=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=stream,stderr=stream)
    def wait_for(marker):
        until=time.monotonic()+140
        while time.monotonic()<until and guest.poll() is None:
            if marker in log.read_bytes():return
            time.sleep(.25)
        raise RuntimeError(f'Fixture builder did not reach {marker!r}: {log}')
    try:
        wait_for(b'root@')
        guest.stdin.write(b"mkdir -p /mnt/test && mount -t 9p -o trans=virtio,version=9p2000.L,ro scripts /mnt/test && bash /mnt/test/prepare-mousepad-boot-fault.sh; printf '\\nPREPARE_RC=%s!\\n' \"$?\"\n")
        guest.stdin.flush()
        wait_for(b'PREPARE_RC=0!')
    finally:
        guest.terminate()
        guest.wait(timeout=20)
(out/'prepared.json').write_text(json.dumps({'parent':str(parent),'signed_b_sha256':receipt['installed_root_sha256'],'boot_order':'B A','boot_environment_unchanged':True},indent=2)+'\n')
