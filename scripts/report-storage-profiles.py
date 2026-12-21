"""Summarize four completed ordinary-install recovery runs and both preflights."""
import hashlib
import json
from pathlib import Path

repo=Path(__file__).resolve().parents[1]
root=(repo/'build/storage-profiles-r1').resolve()
bulk=Path('/Volumes/Seagate/ZunoOS-storage-profiles-r1')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def require_markers(path, markers):
    data=path.read_bytes()
    end=0
    for marker in markers:
        index=data.find(marker.encode(),end)
        if index<0: raise ValueError(f'{path.name}: missing {marker}')
        end=index+len(marker)


def report():
    files=[root/'build-r1.log']
    rows=[]
    footprint=[]
    for arch in ['amd64','arm64']:
        staged=root/(arch+'-stage-r2')/'receipt.json'
        preflight=root/f'{arch}-preflight-r1.log'
        require_markers(preflight,['Insufficient target filesystem space','insufficient target filesystem space',
                                   'STORAGE_SMALL_DESTINATION_REFUSED','STEP_RC=0','reboot: Power down'])
        files.extend([staged,staged.parent/'stage.log',preflight])
        media=json.loads(staged.read_bytes())
        if sha(Path(media['media']))!=media['media_sha256']:raise ValueError('Rescue overlay changed')
        sizes_path=root/f'{arch}-tool-sizes.json'
        sizes=json.loads(sizes_path.read_text())
        candidate=bulk/'build-r1/bin'/arch
        for name,count in sizes['candidate'].items():
            if (candidate/name).stat().st_size!=count:raise ValueError('Tool size mismatch')
        footprint.append(f"{arch}: {sizes['delta_bytes']:,} additional bytes")
        files.extend([sizes_path,root/f'{arch}-size.log'])
        for profile,state in [('factory',512),('desktop',6656)]:
            folder=root/f'{arch}-{profile}-r1'
            p=folder/'verified.json'
            v=json.loads(p.read_text())
            log=folder/'rescue.log'
            bootlog=folder/'recovered-boot.log'
            screen=folder/'recovered-desktop.png'
            require_markers(log,['ALPHA_RESCUE_WRONG_PIN_REFUSED', 'ZUNO_TRUST RESCUE_PIN_VERIFIED',
                f'Encrypted state partition: {state} MiB.', 'M12_INSTALL_COMPLETE', 'ALPHA_PROVISION_EXIT=0',
                'ALPHA_RESCUE_ENCRYPTED_IMAGE_AND_BOTH_SLOTS_OK','STORAGE_AVAILABLE_KIB=',
                'ZUNO_RESCUE REFUSED unsupported image size','STORAGE_UNSUPPORTED_SIZE_REFUSED','BINDING_CREATED',
                'STORAGE_HEADER_FAULT_CONFIRMED','ZUNO_RESCUE REFUSED binding digest refused','RESTORED_NEW_COPY',
                'STORAGE_RECOVERY_UNLOCK','storage-proof.txt: OK','STORAGE_RECOVERY_PASSED','STORAGE_TEST_EXIT=0'])
            require_markers(bootlog,['M12_ENCRYPTED_STATE_UNLOCKED','ZUNO_M9 HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','ZUNO_M110 UNLOCKED'])
            if (sha(log)!=v['serial_sha256'] or sha(screen)!=v['boot']['screen_sha256']
                or sha(bootlog)!=v['boot']['serial_sha256'] or v['state_bytes']!=state<<20):
                raise ValueError('Receipt mismatch')
            rows.append(f"{arch:5}  {profile:7}  {v['image_bytes']>>20:9}  {state:9}  {v['free_kib']:12}  PASS")
            files.extend([p,log,bootlog,screen])
    text='''ZunoOS 1.3.10 engineering rescue qualification
6 December 2026

The offline installer creates a larger encrypted state partition at installation
time when the operator appends --desktop-storage to zuno-provision. The existing
command creates the factory profile. The new image is built from an authenticated
template, on an ext4 workspace. Only new regular virtual disk images are supported.

QEMU results
CPU    Profile  Image MiB  State MiB      Free KiB  Recovery
'''+ '\n'.join(rows)+'''

Both root slots matched the authenticated 1.3.10 root on every installation.
Each case wrote a file in encrypted user storage, bound its LUKS2 header backup
to the disk geometry, erased the header of the disposable source, and confirmed
the source partition no longer identified as LUKS. Rescue refused an invalid
binding digest and produced a separate recovered image with the correct binding.
A byte comparison covered both ranges outside the header. The recovery credential
unlocked the restored file with its original SHA-256. The exported disk matched
the restored image, then booted normally to graphical login and the unlocked
desktop on slot A.

Both architectures refused an unsupported image size. Both frontends and
backends refused a 3500 MiB ext4 workspace for desktop provisioning before a
destination image or partial file was created. The frontend requested no
credentials on that path.

The candidate uses the existing signed OS root and authenticated template. The
rebuilt installer and rescue binaries are engineering artifacts for QEMU. A newly
signed release index covering these tools and media remains pending. Physical
ARM64 also remains pending. The QEMU disks are retained on Seagate.

The next app check is guided uninstall, retention and reinstall from the new
desktop profile, followed by signed update and rollback with the retained data.
'''
    text += "\nCombined on-disk size change for the three rescue utilities\n" + "\n".join(footprint) + "\nThe ordinary desktop image uses its existing signed root.\n"
    path=root/'Storage-profile-results.txt' 
    path.write_text(text)
    files.append(path)
    sums=root/'Evidence-SHA256SUMS'
    sums.write_text(''.join(f'{sha(f)}  {f.relative_to(root)}\n' for f in files))
    print(path)

if __name__=='__main__':report()
