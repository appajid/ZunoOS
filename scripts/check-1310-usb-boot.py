"""Boot the x86 rescue overlay as the only USB mass-storage device, in QEMU."""
import argparse
import json
from pathlib import Path
import runpy
import subprocess
import time

h=runpy.run_path(str(Path(__file__).with_name('prepare-1310-admission-rescue.py')))


def run(attempt):
    arch='amd64'
    folder=h['evidence']/arch/f'run-{attempt}'
    proof=json.loads((folder/'verification.json').read_text())
    image=Path(proof['overlay'])
    if h['digest'](image)!=proof['overlay_sha256']:
        raise ValueError('Unsigned template changed')
    log=folder/'usb-mass-storage.log'
    cmd=['qemu-system-x86_64','-machine','q35','-accel','tcg','-cpu','max','-m','1024','-smp','2',
         '-display','none','-serial','stdio','-monitor','none','-nic','none','-device','qemu-xhci',
         '-drive',f'file={image},format=qcow2,readonly=on,if=none,id=labmedia',
         '-device','usb-storage,drive=labmedia,bootindex=1']
    outcome='timeout'
    with log.open('xb') as output:
        guest=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT)
        try:
            deadline=time.monotonic()+180
            while time.monotonic()<deadline:
                trace=log.read_bytes()
                if b'ZUNO_RESCUE_READY' in trace:
                    outcome='rescue console reached'
                    break
                if b'ALERT!  /dev/vda3 does not exist' in trace or b'Gave up waiting for root file system device' in trace:
                    outcome='kernel could not find rescue root over USB'
                    break
                if guest.poll() is not None:
                    outcome='guest exited before rescue console'
                    break
                time.sleep(1)
        finally:
            if guest.poll() is None:
                guest.terminate()
            guest.wait(timeout=15)
    (folder/'usb-bus.json').write_text(json.dumps(dict(qemu_bus='usb-storage',architecture=arch,
        result=outcome,serial_sha256=h['digest'](log),overlay_sha256=proof['overlay_sha256'],
        physical_test=False),indent=2)+'\n')
    print(outcome)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('attempt',type=int)
    run(p.parse_args().attempt)
