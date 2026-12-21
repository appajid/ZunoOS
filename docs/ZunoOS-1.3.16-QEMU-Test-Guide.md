# ZunoOS 1.3.16 Managed Alpha

This test uses disposable virtual machines only. Keep network access disabled. The installer has a local administrative console. Use a trusted host, keep your screen and keyboard private, and use test data only. Never write this image to a USB drive or physical disk.

## Choose a matching pair

| Guest | QEMU machine | Base installer | Signed update |
| --- | --- | --- | --- |
| x86-64 | q35, BIOS | ZunoOS-x86-64-QEMU-installer-1.3.10-picker.img.zst | ZunoOS-x86-64-1.3.16.raucb |
| ARM64 | virt, UEFI | ZunoOS-arm64-QEMU-installer-1.3.10-picker.img.zst | ZunoOS-arm64-1.3.16.raucb |

The installer creates a 1.3.10 desktop with the update picker. The matching update delivers 1.3.16. Get both assets and SHA256SUMS from the same GitHub prerelease. The automatic source archives contain documentation only. Android and Windows runtimes and third-party apps are separate.

## Check the downloads

In an empty working directory containing only the two downloads and SHA256SUMS, choose the architecture and verify both files before decompressing. This example uses x86-64. For ARM64 set `cpu=arm64`.

```sh
cpu=x86-64
base="ZunoOS-$cpu-QEMU-installer-1.3.10-picker.img.zst"
update="ZunoOS-$cpu-1.3.16.raucb"
awk -v a="$base" -v b="$update" '$2==a || $2==b' SHA256SUMS > selected.sha256
test "$(wc -l < selected.sha256)" -eq 2 &&
shasum -a 256 -c selected.sha256 &&
zstd -d "$base" -o installer.img &&
mkdir updates &&
cp "$update" updates/managed-alpha-update.raucb
```

Stop on any error. The download checksums detect transfer errors. They are not an independently signed release index. The rescue environment verifies its pinned installer template and the desktop updater verifies the signed update.

## Provision an isolated VM

1. Prepare a new 12 GiB or larger virtual workspace with an ext4 filesystem labelled `ZUNOWORK`. Use a new regular file. The installer does not format or repartition drives. Allow extra space for the uncompressed 3.5 GiB installer, the exported 8,900 MiB disk and backups.
2. Use two virtual CPUs, 1 GiB of RAM and a serial console. Attach `installer.img` read-only as the first virtio block disk with boot priority 1. Attach the workspace as the second writable virtio disk. Use no network or host shares. ARM64 requires AArch64 UEFI and a private copy of the firmware variables.
3. At the rescue prompt confirm that the intended workspace is mounted at `/work`. Check the architecture and pin. The x86-64 pin uses the label `amd64`. Stop if any check fails.

```sh
cat /etc/zunoos/install-source.pin
zuno-rescue-verify verify-rescue-pin &&
read arch pin < /etc/zunoos/install-source.pin &&
zuno-provision /payload/install-template.img /work/installed.img "$arch" "$pin" --create-new-image --desktop-storage
```

4. Choose three different credentials for disk unlock, recovery and desktop login. Wait for successful completion. Keep the private recovery header separately. Follow the binding instructions in `/usr/share/zunoos/rescue-operator.txt` before leaving the installer. Never share the resulting disk, header, binding or credentials.
5. Sync and unmount the workspace, then shut down the guest. Use a Linux VM to export the new `installed.img` from the ext4 workspace. Preserve an untouched copy.

## Start the desktop and update

Boot the exported disk as the first virtio block disk without the rescue image or workspace. Use a virtio GPU at 1024 × 768, USB keyboard and tablet, and serial console for disk unlock. Use four virtual CPUs and 4 GiB RAM for app testing. The test environment used QEMU on Apple Silicon, TCG for x86-64 and HVF for ARM64. ARM64 desktop tests used UEFI with ACPI off and a QEMU device tree configured for the guest RTC. Physical ARM64 is untested.

Share the folder containing only the matching update, read-only, using this QEMU option from the working directory.

```text
-virtfs local,path=updates,mount_tag=zuno-updates,security_model=none,readonly=on
```

Sign in and press F12. Check for 1.3.10 on slot A. Press U, select `managed-alpha-update.raucb`, review the selection, and confirm **Install signed update**. Wait for **Update verified**. If verification fails, keep the original disk and stop. Shut down cleanly, restart, and check that F12 shows **1.3.16 on slot B**.

## Testing limits

An earlier x86-64 test encountered a kernel panic. Investigation is still open. Android startup can take several minutes in emulation. The optional Android pack and Notepad APK used in lab testing are not included. Use GitHub Issues to report the guest architecture, OS version, slot, QEMU version, acceleration, steps and observed result. Remove private data from any excerpts.

## Example QEMU setup on Apple Silicon

Use Bash, QEMU with 9p support, zstd and the device-tree tools. These examples describe the lab profile. Run each block from your private working directory. Use a different directory per architecture. Keep the console local and disable terminal recording.

Set `cpu` as above, then select the guest. Adjust the firmware directory for your QEMU installation.

```bash
umask 077
case "$cpu" in
  x86-64)
    vm=(qemu-system-x86_64 -machine q35 -accel tcg -cpu max)
    ;;
  arm64)
    fw=/opt/homebrew/share/qemu
    test -f vars.fd || cp "$fw/edk2-arm-vars.fd" vars.fd
    vm=(qemu-system-aarch64 -machine virt -accel hvf -cpu host
        -drive "if=pflash,unit=0,format=raw,readonly=on,file=$fw/edk2-aarch64-code.fd"
        -drive if=pflash,unit=1,format=raw,file=vars.fd)
    ;;
esac
common=(-vga none -monitor none -serial stdio -nic none
        -object rng-random,id=rng,filename=/dev/urandom -device virtio-rng-pci,rng=rng)
```

Prepare a **new regular file** on a Linux system with e2fsprogs. Stop if the name is already in use. If using a Linux VM for this step, transfer only the unmounted workspace to the QEMU host. Sparse files may take up their full size when copied.

```bash
test ! -e work.raw && test ! -L work.raw &&
qemu-img create -f raw work.raw 16G &&
mkfs.ext4 -m 0 -L ZUNOWORK work.raw
```

Start the installer, follow the provisioning steps above, and shut down before exporting the image.

```bash
"${vm[@]}" "${common[@]}" -m 1024 -smp 2 -display none \
  -drive file=installer.img,format=raw,if=none,id=os,readonly=on \
  -device virtio-blk-pci,drive=os,bootindex=1 \
  -drive file=work.raw,format=raw,if=virtio
```

With the installer powered off, mount the workspace read-only in your Linux environment and copy the installed image to a private regular file. The desktop profile image should be 9,332,326,400 bytes. Use that exported file as `installed.img` in the next command. Preserve your original workspace privately.

For ARM64, configure the guest RTC and private firmware variables for the desktop. Skip this block on x86-64.

```bash
qemu-system-aarch64 -machine virt,acpi=off,dumpdtb=guest.dtb \
  -accel hvf -cpu host -m 1024 -smp 2 -nic none -display none \
  -vga none -monitor none -serial null
rtc=$(fdtget -l guest.dtb / | grep '^pl031@')
test "$(fdtget -t s guest.dtb "/$rtc" compatible)" = "arm,pl031 arm,primecell" &&
fdtput -t s guest.dtb "/$rtc" compatible arm,primecell
vm[2]=virt,acpi=off
vm+=(-dtb guest.dtb)
```

Boot the desktop. Use the terminal to unlock the disk, then sign in graphically. Repeat the command after shutting down to check the new slot.

```bash
"${vm[@]}" "${common[@]}" -m 4096 -smp 4 \
  -drive file=installed.img,format=raw,if=none,id=os \
  -device virtio-blk-pci,drive=os,bootindex=1 \
  -device virtio-gpu-pci,xres=1024,yres=768 -device qemu-xhci \
  -device usb-kbd -device usb-tablet \
  -virtfs local,path=updates,mount_tag=zuno-updates,security_model=none,readonly=on
```
