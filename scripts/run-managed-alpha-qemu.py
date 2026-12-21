"""Verify the managed Alpha slot and rescue pins in booted disposable QEMU media."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ARCHES = ("amd64", "arm64")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Guest:
    def __init__(self, arch, image, log, temporary, extras=(), readonly=False, *, image_format="raw",
                 arm_device_tree=False, prioritize_os_disk=False, memory_mib=1024, vcpus=2, serial_tcg=False):
        arm = arch == "arm64"
        if arm and serial_tcg:
            raise ValueError('Serial TCG is only available on the x86-64 profile')
        accel = 'hvf' if arm else ('tcg,thread=single' if serial_tcg else 'tcg')
        machine = ("virt,acpi=off" if arm_device_tree else "virt") if arm else "q35"
        self.log = log
        self.offset = 0
        self.unlock_count = 0
        self.unlock_sent_monotonic = None
        args = [
            "qemu-system-aarch64" if arm else "qemu-system-x86_64", "-machine", machine,
            "-accel", accel, "-cpu", "host" if arm else "max",
            "-m", str(memory_mib), "-smp", str(vcpus), "-display", "none", "-vga", "none",
            "-monitor", "none", "-serial", "stdio", "-nic", "none",
            "-drive", f"file={image},format={image_format},if=virtio" + (",readonly=on" if readonly else ""),
            "-object", "rng-random,id=rng,filename=/dev/urandom", "-device", "virtio-rng-pci,rng=rng",
        ]
        if prioritize_os_disk:
            drive = args.index("-drive") + 1
            options = args[drive].replace("if=virtio", "if=none,id=zuno-os")
            args[drive:drive+1] = [options, "-device", "virtio-blk-pci,drive=zuno-os,bootindex=1"]
        if arm:
            firmware = Path("/opt/homebrew/share/qemu")
            variables = temporary / "vars.fd"
            shutil.copyfile(firmware / "edk2-arm-vars.fd", variables)
            args += [
                "-drive", f"if=pflash,unit=0,format=raw,readonly=on,file={firmware}/edk2-aarch64-code.fd",
                "-drive", f"if=pflash,unit=1,format=raw,file={variables}",
            ]
        with log.open("xb") as stream:
            self.process = subprocess.Popen(args + list(extras), stdin=subprocess.PIPE, stdout=stream, stderr=stream)

    def send(self, command):
        self.process.stdin.write((command + "\n").encode())
        self.process.stdin.flush()

    def wait(self, marker, key=None, timeout=360):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            raw = self.log.read_bytes()
            # UI events reset offset. A fault before that cursor must still
            # reject the boot before another unlock prompt or a success marker.
            if b'Kernel panic - not syncing:' in raw:
                raise RuntimeError(f"guest kernel panic waiting for {marker}; see {self.log}")
            if b'] Oops:' in raw or b'Internal error: Oops' in raw:
                raise RuntimeError(f"guest kernel oops waiting for {marker}; see {self.log}")
            unlocks = raw.count(b"Enter passphrase for ")
            if key is not None and unlocks > self.unlock_count:
                self.send(key)
                self.unlock_sent_monotonic = time.monotonic()
                self.unlock_count += 1
            position = raw.find(marker.encode(), self.offset)
            if position >= 0:
                end = position + len(marker)
                segment = raw[self.offset:end]
                self.offset = end
                return segment
            if self.process.poll() is not None:
                break
            time.sleep(0.25)
        raise RuntimeError(f"guest did not reach {marker}; see {self.log}")

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=15)

    def shutdown(self, command):
        self.send(command)
        self.wait("reboot: Power down")
        if self.process.wait(timeout=30) != 0:
            raise RuntimeError(f"unclean QEMU exit; see {self.log}")


def expected_files(work, roles):
    return {
        f"{role}/{name}": digest(work / "public" / role / name)
        for role in roles for name in ("ca.pem", "leaf.pem", "crl.pem")
    }


def check_policies(guest, work, roles):
    checks = [
        f"printf '%s  %s\\n' {value} /usr/lib/zunoos/trust/{name} | sha256sum -c"
        for name, value in expected_files(work, roles).items()
    ]
    checks.append("printf 'ALPHA_PIN_SET_OK\\n'")
    guest.send(" && ".join(checks))
    guest.wait("ALPHA_PIN_SET_OK")


def test_slot(arch, work, evidence, slot, keys, mode):
    build = work / arch
    image = build / "qa-slots.img"
    serial = evidence / f"{arch}-slot-{slot}-{mode}.serial.log"
    media = build / "fixtures"
    extras = (
        "-device", "virtio-gpu-pci,xres=1024,yres=768",
        "-fsdev", f"local,id=fixture,path={media},security_model=none,readonly=on",
        "-device", "virtio-9p-pci,fsdev=fixture,mount_tag=alpha-fixtures",
    )
    with tempfile.TemporaryDirectory(prefix="alpha-slot-qa-", dir="/private/tmp") as folder:
        guest = Guest(arch, image, serial, Path(folder), extras)
        try:
            guest.wait(f"ZUNO_M9 GRUB_SELECT slot={slot}", keys["disk"])
            guest.wait(f"ZUNO_M9 HEALTHY slot={slot}", keys["disk"])
            guest.send("stty -echo; printf '\\nALPHA_DEBUG_SHELL_READY\\n'")
            guest.wait("\nALPHA_DEBUG_SHELL_READY")
            check_policies(guest, work, ("update", "bootstrap"))
            guest.send(
                f"grep -Fx 'compatible=zunoos-managed-alpha-{arch}-update' /etc/rauc/system.conf && "
                "test \"$(cat /var/lib/zuno-user/c2-persistence.txt)\" = 'A3.2 saved note!' && "
                "mount -t 9p -o trans=virtio,version=9p2000.L,ro alpha-fixtures /state/inbox && "
                "printf 'ALPHA_SLOT_CONTEXT_OK\\n'"
            )
            guest.wait("ALPHA_SLOT_CONTEXT_OK")
            if mode == "post-install":
                guest.shutdown("sync; systemctl poweroff")
            else:
                candidate = "foreign.raucb" if mode == "pending" else "managed-alpha.raucb"
                guest.send(
                    f"/usr/lib/zunoos/zuno-update stage {candidate}; result=$?; "
                    'while [ "$result" = 75 ]; do sleep 1; /usr/lib/zunoos/zuno-update stage-status; result=$?; done; '
                    'printf "ALPHA_STAGE_EXIT=%s\\n" "$result"'
                )
                expected = "1" if mode == "pending" else "0"
                trace = guest.wait(f"ALPHA_STAGE_EXIT={expected}", timeout=900)
                if mode == "pending":
                    if b"cms-chain-signature-time-crl" not in trace or b"TRUST_REFUSED inactive_slot_untouched=1" not in trace:
                        raise RuntimeError(f"unexpected refusal in {serial}")
                    next_order = "B A" if slot == "A" else "A B"
                    guest.shutdown(
                        f"grub-editenv /boot-state/grub/grubenv set 'ORDER={next_order}' && sync && systemctl poweroff"
                    )
                else:
                    manifest = digest(build / "update-manifest.raucm").encode()
                    expected_trust = b"ZUNO_TRUST VERIFIED manifest_sha256=" + manifest + b" payload_verity=1"
                    if expected_trust not in trace or b"INSTALL_WORKER_COMPLETE verified_exit=0" not in trace:
                        raise RuntimeError(f"authenticated installation marker missing in {serial}")
                    guest.shutdown("sync; systemctl poweroff")
        finally:
            guest.close()
    if any(value.encode() in serial.read_bytes() for value in keys.values()):
        raise RuntimeError("test unlock unexpectedly present in serial log")
    return {"slot": slot, "mode": mode, "log": serial.name, "sha256": digest(serial)}


def provision_from_signed_rescue(guest, arch, build, keys, *, expected_version=None, desktop_storage=False):
    pin = (build / "rescue-template-pin.txt").read_text().split()[2]
    guest.send(
        "test \"$(findmnt -n -o OPTIONS /payload | cut -d, -f1)\" = ro && "
        "test \"$(findmnt -n -o FSTYPE /work)\" = ext4 && "
        "test -r /payload/install-template.img && printf 'ALPHA_RESCUE_MOUNTS_OK\\n'"
    )
    guest.wait("ALPHA_RESCUE_MOUNTS_OK")
    guest.send(
        f"zuno-install install /payload/install-template.img /work/refused.img {arch} "
        + "0" * 64
        + " --erase-new-virtual-disk; result=$?; "
        '[ "$result" -ne 0 ] && [ ! -e /work/refused.img ] && [ ! -e /work/refused.img.partial ] '
        "&& printf 'ALPHA_RESCUE_WRONG_PIN_REFUSED\\n'"
    )
    refused = guest.wait("ALPHA_RESCUE_WRONG_PIN_REFUSED")
    if b"trusted installation pin mismatch" not in refused:
        raise RuntimeError("rescue refused the wrong pin for an unexpected reason")
    guest.send(
        f"zuno-provision /payload/install-template.img /work/managed-alpha.img {arch} {pin} "
        + ("--create-new-image --desktop-storage" if desktop_storage else "--create-new-image")
        + "; printf 'ALPHA_PROVISION_EXIT=%s\\n' \"$?\""
    )
    trust = guest.wait("Disk unlock: ")
    if b"ZUNO_TRUST RESCUE_PIN_VERIFIED" not in trust:
        raise RuntimeError("rescue did not authenticate the template pin before its first prompt")
    guest.send(keys["disk"])
    for prompt, role in (
        ("Confirm disk unlock: ", "disk"), ("Recovery: ", "recovery"),
        ("Confirm recovery: ", "recovery"), ("Desktop password: ", "login"),
        ("Confirm desktop password: ", "login"),
    ):
        guest.wait(prompt)
        guest.send(keys[role])
    installed = guest.wait("ALPHA_PROVISION_EXIT=0", timeout=1500)
    for marker in (
        b"M12_INSTALL_PHASE copy_verified",
        b"M12_INSTALL_PHASE encryption_and_recovery_created",
        b"M12_INSTALL_PHASE state_finalized",
        f"M12_INSTALL_COMPLETE arch={arch}".encode(),
    ):
        if marker not in installed:
            raise RuntimeError(f"rescue provisioning did not record {marker!r}")
    root = build / "managed-alpha.squashfs"
    root_hash = digest(root)
    version_checks = ""
    if expected_version in ("1.3.1", "1.3.10"):
        # Inspect the same read-only partition devices used for the payload hashes.
        version_checks = (
            'mkdir /run/rc2-version && '
            '{ for slot in 4 5; do '
            'mount -t squashfs -o ro "${loop}p$slot" /run/rc2-version || exit 1; '
            'version=$(cat /run/rc2-version/usr/lib/zunoos/system-version); '
            f'umount /run/rc2-version && test "$version" = {expected_version} || exit 1; '
            'printf "RC2_INSTALLED_RESCUE_SLOT_%s_VERSION=%s\\n" "$slot" "$version"; done; } && '
        )
    elif expected_version is not None:
        raise ValueError("Unsupported expected rescue slot version")
    guest.send(
        "( test \"$(stat -c %a /work/managed-alpha.img)\" = 600 && "
        "test ! -e /work/managed-alpha.img.partial && "
        "test \"$(stat -c %a /work/managed-alpha.luks-header)\" = 600 && "
        # Give the provisioner's detach events time to complete before reusing a
        # loop, then wait for udev to publish all three partition devices.
        "udevadm settle --timeout=30 && "
        "loop=$(losetup --read-only --find --show --partscan /work/managed-alpha.img) && "
        'udevadm settle --timeout=30 && '
        'for part in 4 5 6; do n=0; while [ ! -b "${loop}p$part" ] && [ "$n" -lt 30 ]; '
        'do sleep 1; n=$((n+1)); done; test -b "${loop}p$part" || exit 1; done && '
        "cryptsetup isLuks \"${loop}p6\" && "
        f'test "$(head -c {root.stat().st_size} "${{loop}}p4" | sha256sum | cut -d\' \' -f1)" = {root_hash} && '
        f'test "$(head -c {root.stat().st_size} "${{loop}}p5" | sha256sum | cut -d\' \' -f1)" = {root_hash} && '
        + version_checks
        + 'losetup -d "$loop" && printf "ALPHA_RESCUE_ENCRYPTED_IMAGE_AND_BOTH_SLOTS_OK\\n"'
        + "; ); printf '\\nALPHA_RESCUE_INSPECTION_DONE\\n'"
    )
    inspection = guest.wait("ALPHA_RESCUE_INSPECTION_DONE", timeout=900)
    if b"ALPHA_RESCUE_ENCRYPTED_IMAGE_AND_BOTH_SLOTS_OK" not in inspection:
        raise RuntimeError(f"Installed-image inspection failed; see {guest.log}")


def test_rescue(arch, work, evidence, mode, keys):
    build = work / arch
    filename = "managed-rescue-signing-pending.img" if mode == "pending" else "managed-rescue.img"
    image = build / filename
    serial = evidence / f"{arch}-rescue-{mode}.serial.log"
    workspace = build / "signed-rescue-work.img"
    extras = ("-drive", f"file={workspace},format=raw,if=virtio,discard=unmap") if mode == "signed" else ()
    with tempfile.TemporaryDirectory(prefix="alpha-rescue-qa-", dir="/private/tmp") as folder:
        guest = Guest(arch, image, serial, Path(folder), extras, readonly=True)
        try:
            guest.wait("ZUNO_RESCUE# ")
            guest.send("stty -echo; printf '\\nALPHA_RESCUE_SHELL_READY\\n'")
            guest.wait("\nALPHA_RESCUE_SHELL_READY")
            check_policies(guest, work, ("rescue", "bootstrap"))
            if mode == "signed":
                provision_from_signed_rescue(guest, arch, build, keys)
            else:
                fixture = work.parent / "a33-ca-replacement-r1" / arch / "pins/new-pin-new.cms"
                data = fixture.read_bytes()
                guest.send(": >/tmp/foreign.cms")
                for offset in range(0, len(data), 80):
                    encoded = "".join(f"\\{byte:03o}" for byte in data[offset:offset + 80])
                    guest.send(f"printf '{encoded}' >>/tmp/foreign.cms")
                guest.send("zuno-rescue-verify verify-rescue-pin /tmp/foreign.cms; "
                           "printf 'ALPHA_FOREIGN_RESCUE_EXIT=%s\\n' \"$?\"")
                if b"cms-chain-signature-time-crl" not in guest.wait("ALPHA_FOREIGN_RESCUE_EXIT=2"):
                    raise RuntimeError("rescue rejected the fixture for an unexpected reason")
                guest.send("zuno-provision --help; printf 'ALPHA_PROVISION_EXIT=%s\\n' \"$?\"")
                trace = guest.wait("ALPHA_PROVISION_EXIT=2")
                if b"ZUNO_TRUST REFUSED file-open" not in trace or b"Usage: zuno-provision" in trace:
                    raise RuntimeError("unsigned rescue reached the provisioning parser")
            guest.shutdown("sync; poweroff -f")
        finally:
            guest.close()
    if any(value.encode() in serial.read_bytes() for value in keys.values()):
        raise RuntimeError("test unlock unexpectedly present in rescue serial log")
    return {"mode": mode, "log": serial.name, "sha256": digest(serial)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arch", choices=ARCHES)
    parser.add_argument("mode", choices=("pending", "signed"))
    parser.add_argument("target", choices=("slots", "rescue"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    work = (root / "build/a33-managed-alpha-r1").resolve()
    evidence = root / "evidence/a3.3-managed-alpha-r1"
    keys = json.loads((root / "config/c2-credentials.local.json").read_text())[args.arch]
    if args.target == "slots":
        result = [test_slot(args.arch, work, evidence, slot, keys, args.mode) for slot in ("A", "B")]
        if args.mode == "signed":
            result.append(test_slot(args.arch, work, evidence, "A", keys, "post-install"))
    else:
        result = test_rescue(args.arch, work, evidence, args.mode, keys)
    (evidence / f"{args.arch}-{args.target}-{args.mode}.json").write_text(json.dumps(result, indent=2) + "\n")
    print(args.arch, args.target, args.mode, "verified", flush=True)


if __name__ == "__main__":
    main()
