"""Ordinary preview boot: the verification collector must disable itself."""
import hashlib,json,re,subprocess,tempfile,time
from pathlib import Path
from test_graphics import REPO,QMP,png_from_ppm

def run(arch,image,out):
    out.mkdir(parents=True,exist_ok=True);log=out/f'{arch}-ordinary.serial.log';result=out/f'{arch}-ordinary.json'
    if log.exists() or result.exists():raise ValueError('existing smoke evidence')
    subprocess.run([str(REPO/'target/release/zuno'),'verify',str(image)],check=True)
    with tempfile.TemporaryDirectory(prefix='zuno-m5-smoke-',dir='/tmp') as tmp:
        sock=Path(tmp)/'qmp.sock'
        cmd=['qemu-system-x86_64' if arch=='amd64' else 'qemu-system-aarch64','-accel','tcg','-smp','2','-m','1024','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-snapshot','-machine','q35' if arch=='amd64' else 'virt','-cpu','max' if arch=='amd64' else 'cortex-a72','-vga','none','-device','virtio-gpu-pci','-device','qemu-xhci,id=xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image.resolve()}/rootfs.ext4,format=raw,if=virtio','-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append',f'root=/dev/vda rw console={"ttyS0" if arch=="amd64" else "ttyAMA0"} loglevel=4']
        process=None;qmp=None
        def wait(marker,count=1):
            until=time.monotonic()+90
            while time.monotonic()<until:
                text=log.read_text(errors='replace')
                if (bool(marker(text)) if callable(marker) else text.count(marker)>=count):return
                if process.poll() is not None or 'ZUNO_M5 ERROR' in text:raise RuntimeError('ordinary boot failed')
                time.sleep(.05)
            raise TimeoutError(marker)
        try:
            with log.open('xb') as output:
                process=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=output,stderr=output)
                until=time.monotonic()+15
                while not sock.exists():
                    if time.monotonic()>until:raise TimeoutError('QMP')
                    time.sleep(.05)
                qmp=QMP(sock);wait('ZUNO_M5 FRAME');wait('M5_COLLECTOR_DISABLED');wait('revision=0 reduced_motion=0 commits=0')
                qmp.key('o');wait('M5_PICKER_REQUEST');wait('ZUNO_M5 FRAME',count=2);qmp.key('tab');qmp.key('ret');wait('M5_PORTAL_CANCEL');wait('ZUNO_M5 NO_GRANT')
                qmp.key('o');wait('M5_PICKER_REQUEST',count=2);wait('ZUNO_M5 FRAME',count=3);qmp.click(160,350);wait('FILE_READ opened=1');time.sleep(.3)
                ppm=out/f'{arch}-ordinary.ppm';qmp.execute('screendump',{'filename':str(ppm.resolve())});pixel_hash=png_from_ppm(ppm,ppm.with_suffix('.png'));ppm.unlink()
                qmp.key('esc');wait(lambda t: re.search(r'zuno-settings\[\d+\]: ZUNO_M5 EXIT .*clean=1',t));time.sleep(.2)
                process.terminate();process.wait(timeout=5)
                raw=log.read_text()
                if not re.search(r'zuno-settings\[\d+\]: ZUNO_M5 EXIT .*clean=1',raw) or 'Fontconfig error:' in raw:raise ValueError('ordinary app exit or font cache failure')
                if 'M5_INPUT_BEGIN' in raw or 'M5_CYCLE' in raw:raise ValueError('test logic ran in ordinary boot')
                result.write_text(json.dumps(dict(arch=arch,collector_disabled=True,write_read_gui=True,clean_exit=True,serial_sha256=hashlib.sha256(log.read_bytes()).hexdigest(),scanout_sha256=pixel_hash),indent=2)+'\n')
                print('M5_ORDINARY_BOOT_PASS '+arch,flush=True)
        finally:
            if qmp:qmp.close()
            if process and process.poll() is None:process.kill();process.wait()
