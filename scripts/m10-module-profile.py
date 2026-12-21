#!/usr/bin/env python3
"""Curate only the disposable QEMU kernel module closure; retain removal provenance."""
from pathlib import Path
import subprocess,json,sys
root=Path(sys.argv[1]);out=Path(sys.argv[2]);kernels=list((root/'lib/modules').iterdir());assert len(kernels)==1
kernel=kernels[0].name
required=['virtio_pci','virtio_blk','virtio_gpu','virtio_console','xhci_pci','usbhid','hid_generic','evdev','squashfs','ext4','loop','dm_verity','9pnet_virtio','9p','autofs4','vfat']
optional=['virtio_input','snd_hda_intel','snd_hda_codec_generic','snd_hda_codec_hdmi','atkbd','psmouse','serio_raw','usb_storage','crc32c_generic','crc32c_intel']
keep=set();selection=[]
for name in required+optional:
 p=subprocess.run(['chroot',str(root),'modprobe','--show-depends','--set-version',kernel,name],capture_output=True,text=True)
 if p.returncode:
  assert name not in required,(name,p.stderr)
  continue
 selection.append(name)
 for line in p.stdout.splitlines():
  if line.startswith('insmod '):keep.add((root/line.split()[1].lstrip('/')).resolve())
removed=[]
for p in kernels[0].rglob('*.ko*'):
 if p.is_file() and p.resolve() not in keep:removed.append(str(p.relative_to(root)));p.unlink()
subprocess.run(['chroot',str(root),'depmod','-a',kernel],check=True)
(root/'etc/initramfs-tools/conf.d/m9-profile').write_text('MODULES=list\n')
early='virtio_pci\nvirtio_blk\nsquashfs\next4\n'
# The trimmed x86 profile must bind the 9p transport before local-fs mounts.
# Loading it only through the filesystem request can race virtio channel discovery.
if kernel.endswith('-amd64'):early+='9pnet_virtio\n9p\n'
(root/'etc/initramfs-tools/modules').write_text(early)
subprocess.run(['chroot',str(root),'update-initramfs','-u','-k',kernel],check=True)
# update-initramfs replaces the original inode; refresh the per-slot GRUB hardlink.
(root/'boot/zuno-initrd').unlink(missing_ok=True)
(root/'boot/zuno-initrd').hardlink_to(root/'boot'/('initrd.img-'+kernel))
previous=json.loads(out.read_text()).get('removed_files',[]) if out.exists() else []
removed=sorted(set(previous+removed))
result={'scope':'QEMU-only module profile; not universal hardware support','kernel':kernel,'selected_modules':selection,'retained_files':sorted(str(p.relative_to(root)) for p in keep),'removed_files':removed,'package_inventory':'source package provenance retained; module removal explicitly recorded'}
out.write_text(json.dumps(result,indent=2)+'\n')
print('M9_MODULE_CLOSURE retained='+str(len(keep))+' removed='+str(len(removed)))
