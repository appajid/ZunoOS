#!/usr/bin/env python3
"""Launch the existing compiler VM with guarded external storage and both shares."""
import argparse,json,os,plistlib,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--check-storage',action='store_true');p.add_argument('--bootstrap',action='store_true');a=p.parse_args()
repo=Path(__file__).resolve().parents[1];cfg=json.loads((repo/'config/storage.local.json').read_text());volume=Path(cfg['volume_mount']);storage=Path(cfg['storage_root'])
assert volume.is_mount(),'Connect Macintosh HD2 before using ZunoOS build storage'
info=plistlib.loads(subprocess.check_output(['/usr/sbin/diskutil','info','-plist',str(volume)]))
assert info.get('VolumeUUID','').upper()==cfg['volume_uuid'].upper(),'Different disk mounted at configured path'
assert info.get('MountPoint')==str(volume) and storage.is_dir(),'Storage unavailable'
assert repo==Path(cfg['source_repo']).resolve(),'Repository identity changed; review local storage configuration'
assert storage.stat().st_dev==volume.stat().st_dev!=repo.stat().st_dev,'Storage must be on the selected separate disk'
print('ZUNO_STORAGE_VERIFIED '+str(storage),flush=True)
if a.check_storage:raise SystemExit(0)
private=Path(cfg['private_root']);assert private.is_dir() and private.stat().st_dev==repo.stat().st_dev,'Private development keys must stay on the internal disk'
assert private.stat().st_mode & 0o077 == 0,'Private directory permissions must be 0700'
work=Path(cfg['workspace'])/'work';assert work.is_symlink() and work.resolve()==(storage/'work').resolve(),'Compiler workspace migration is not complete'
drive=work/cfg['builder_image'];assert drive.is_file()
assert drive.resolve().is_relative_to(Path(cfg['active_vm_root'])) and drive.stat().st_dev==repo.stat().st_dev,'Active compiler disk must remain on the configured internal SSD'
for f in ['m3-builder-vmlinuz','m3-builder-initrd.img']:assert (work/f).is_file()
init='/bin/bash' if a.bootstrap else '/usr/local/sbin/zuno-storage-init'
command=['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-smp','2','-m','3072','-kernel',str(work/'m3-builder-vmlinuz'),'-initrd',str(work/'m3-builder-initrd.img'),'-append',f'root=/dev/vda1 rw console=ttyAMA0 init={init}','-drive',f'file={drive},format=qcow2,if=virtio','-netdev','user,id=net0','-device','virtio-net-pci,netdev=net0','-virtfs',f'local,path={repo},mount_tag=zuno,security_model=none,id=zuno','-virtfs',f'local,path={storage},mount_tag=zuno-storage,security_model=none,id=zunostorage','-virtfs',f'local,path={private},mount_tag=zuno-private,security_model=none,id=zunoprivate','-nographic']
assert not any(',' in str(x) for x in [repo,storage,work,private]),'QEMU path contains a comma'
os.execvp(command[0],command)
