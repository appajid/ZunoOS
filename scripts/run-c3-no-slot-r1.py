from pathlib import Path
import hashlib, json, subprocess, sys, tempfile, time

arch=sys.argv[1]
assert arch in ('amd64','arm64')
arm=arch=='arm64'
image=Path(f'/Volumes/Macintosh HD2/ZunoOS/private/C3-r1/c2-r1-{arch}/media-r5/no-eligible.img')
log=Path('evidence/c3-r1')/f'{arch}-no-eligible-slot.serial.log'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with tempfile.TemporaryDirectory(prefix='c3-no-slot-',dir='/private/tmp') as td:
    td=Path(td)
    cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial',f'file:{log}','-monitor','none','-nic','none','-drive',f'file={image},format=raw,if=virtio,cache=writeback']
    if arm:
        varsfd=td/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(varsfd)],check=True)
        cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={varsfd}']
    with log.open('xb') as out:
        proc=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        end=time.monotonic()+180
        try:
            while time.monotonic()<end:
                text=log.read_text(errors='replace') if log.exists() else ''
                if 'ZUNO_M9 NO_BOOTABLE_SLOT recovery_media_required=1' in text:break
                if proc.poll() is not None:raise RuntimeError('QEMU exited before no-slot refusal')
                time.sleep(.1)
            else:raise TimeoutError('no-slot refusal marker not observed')
        finally:
            if proc.poll() is None:proc.terminate();proc.wait(timeout=20)
    text=log.read_text(errors='replace')
    assert 'ZUNO_M9 NO_BOOTABLE_SLOT recovery_media_required=1' in text
    assert 'ZUNO_M9 GRUB_SELECT' not in text and 'Enter passphrase' not in text
    result={'result':'verified GRUB refuses boot when A and B are not eligible','arch':arch,'scenario':'A_OK=0 A_TRY=0 B_OK=0 B_TRY=0','rescue_required':True,'image_sha256':sha(image),'serial_sha256':sha(log),'command':cmd,'credentials_used':False,'physical_ARM64':'pending'}
    (Path('evidence/c3-r1')/f'{arch}-no-eligible-slot.json').write_text(json.dumps(result,indent=2)+'\n')
    print('C3_NO_ELIGIBLE_REFUSAL_PASS',arch,flush=True)
