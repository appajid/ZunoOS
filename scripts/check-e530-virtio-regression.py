"""Check that the USB rescue change still locates the correct virtio payload and work disk."""
from pathlib import Path
import json
import runpy
import subprocess
import tempfile

scripts=Path(__file__).resolve().parent
h=runpy.run_path(str(scripts/'prepare-1310-admission-rescue.py'))
source=h['bulk']/'e530-usb-3/engineering-rescue.qcow2'
out=h['evidence']/'e530-usb-3'
result=json.loads((out/'verified.json').read_text())
h['require'](h['digest'](source)==result['overlay_sha256'],'Engineering rescue changed')
with tempfile.TemporaryDirectory(dir=h['bulk']) as temp:
    scratch=Path(temp)
    disk=scratch/'work.qcow2'
    parent=h['build']/'managed-alpha-rc2-r1/amd64/signed-rescue-work.img'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','raw','-b',parent,disk],check=True)
    log=out/'virtio-boot.log'
    guest=h['guest_api']['Guest']('amd64',source,log,scratch,['-drive',f'file={disk},format=qcow2,if=virtio'],
                                  readonly=True,image_format='qcow2',prioritize_os_disk=True)
    try:
        guest.wait('ZUNO_RESCUE# ',timeout=120)
        guest.send("stty -echo; echo VIRTIO_''READY")
        guest.wait('VIRTIO_READY')
        guest.send('test "$(findmnt -rn -o SOURCE /payload)" = /dev/vda4 && test "$(blockdev --getro /dev/vda)" = 1 && '
                   'test "$(findmnt -rn -o SOURCE /work)" = /dev/vdb && test "$(blkid -s LABEL -o value /dev/vdb)" = ZUNOWORK && '
                   'test -s /payload/install-template.img && echo VIRTIO_REGRESSION_PASSED')
        guest.wait('VIRTIO_REGRESSION_PASSED',timeout=30)
        guest.shutdown('poweroff -f')
    finally:
        guest.close()
    (out/'virtio.json').write_text(json.dumps(dict(boot_disk_sha256=result['overlay_sha256'],serial_sha256=h['digest'](log),
        payload='/dev/vda4',work='/dev/vdb',physical_test=False),indent=2)+'\n')
