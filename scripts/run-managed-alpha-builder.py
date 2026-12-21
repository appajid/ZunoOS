"""Run the bounded Managed Alpha build in the offline retained compiler VM."""
import argparse
import fcntl
from pathlib import Path
from android_systemui_candidate import candidate_dir
import re
import subprocess
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("architectures", nargs="+", choices=("amd64", "arm64"))
parser.add_argument("--log", type=Path, required=True)
parser.add_argument(
    "--phase", choices=("images", "qa", "seal", "rescue-work", "signed-audit", "package-prep",
                        "session-gate", "session-arm-probe", "rc2", "rc2-auth-boot", "rc2-seal",
                        "rc2-rescue-work", "rc2-version", "rc2-r2-seal", "rc2-r2-inventory", "rc2-desktop-display", "rc2-desktop-audit",
                        "rc2-r3", "rc2-r3-seal", "app-profile", "android-kernel", "android-packages", "android-pack", "app-revise", "app-final", "app-network", "app-modules", "app-initrd", "app-crypto-trace", "app-clean", "app-launch", "app-status", "app-cold", "android-native-pack", "notepad-ab", "notepad-state", "notepad-audit", "notepad-ab-r2", "notepad-audit-r2", "app-startup-recovery", "android-systemui-audit", "android-systemui-package", "guided-7zip", "guided-apk", "a4-uninstall", "guided-tablet", "android-cold-launch", "android-cold-launch-r2", "android-repack", "android-bytecode", "android-desktop-wallpaper", "android-pack-ranges", "android-verity-pack", "android-qemu-media", "android-art-profile","android-launch-readahead","android-boot-art","android-desktop-handoff","android-services-art","android-fast-pack","android-unlock-event","android-small-blocks","native-editor-pack","native-editor-root","mousepad-ab","native-net-pack","native-net-root","native-gnumeric-pack","native-gnumeric-root","native-abiword-pack","native-abiword-root","native-drawing-pack","native-drawing-root","native-geany-pack","native-geany-root","native-xarchiver-pack","native-xarchiver-root","net-ab","gnumeric-ab","abiword-ab","drawing-ab","geany-ab","xarchiver-ab","a4-uninstall-ab","fresh-retention-ab"),
    default="images",
)
args = parser.parse_args()
repo = Path(__file__).resolve().parents[1]
workspace = repo.parents[1]
work = workspace / "work"
previous = (repo / "build/a33-ca-replacement-r1").resolve()
export = (repo / "build/a33-managed-alpha-r1").resolve()
if args.phase == "package-prep":
    previous = export
    export = (repo / "build/managed-alpha-1.3.0-qemu-rc1-tests").resolve()
if args.phase in ("session-gate", "session-arm-probe"):
    previous = export
    export = (repo / "build/alpha-session-gate-r1").resolve()
    export.mkdir(exist_ok=True)
if args.phase in ("rc2", "rc2-auth-boot", "rc2-seal", "rc2-rescue-work", "rc2-version", "rc2-r2-seal"):
    previous = export
    export = (repo / ("build/managed-alpha-rc2-r2" if args.phase in ("rc2-version", "rc2-r2-seal")
                      else "build/managed-alpha-rc2-r1")).resolve()
if args.phase in ("rc2-r3", "rc2-r3-seal"):
    previous = export
    export = (repo / "build/managed-alpha-rc2-r3").resolve(strict=True)
if args.phase == "rc2-r2-inventory":
    previous = (repo / "build/managed-alpha-rc2-r2").resolve()
    export = (previous.parent.parent / "releases/.zuno-rc2-r2-package-inventory").resolve()
    export.mkdir(mode=0o700)
if args.phase in ("rc2-desktop-display", "rc2-desktop-audit"):
    previous = (repo / "build/managed-alpha-rc2-r2").resolve()
    export = previous.parent.parent / "releases/Managed-Alpha-1.3.1-QEMU-RC2-R2-Desktop-Fix-Engineering"
    export.mkdir(mode=0o700, exist_ok=True)
if args.phase in ("app-profile", "android-kernel", "android-packages", "android-pack", "app-revise", "app-final", "app-network", "app-modules", "app-initrd", "app-crypto-trace", "app-clean", "app-launch", "app-status", "app-cold", "android-native-pack"):
    previous = (repo / "build/managed-alpha-rc2-r3").resolve(strict=True)
    export = (repo / "build/desktop-app-integration-r1").resolve(strict=True)
if args.phase in ("notepad-ab", "notepad-state", "notepad-audit", "notepad-ab-r2", "notepad-audit-r2"):
    previous = (repo / "build/desktop-app-integration-r1/r11").resolve(strict=True)
    export = (repo / "build/notepad-ab-persistence-r1").resolve(strict=True)
if args.phase == "app-startup-recovery":
    previous = (repo / "build/desktop-app-integration-r1/r11").resolve(strict=True)
    export = (repo / "build/android-startup-after-rollback-r1/revision-2").resolve(strict=True)
if args.phase == "android-systemui-audit":
    previous = (repo / "build/desktop-app-integration-r1").resolve(strict=True)
    export = (repo / "build/android-systemui-after-rollback-r1").resolve(strict=True)
if args.phase == "android-systemui-package":
    previous = (repo / "build/desktop-app-integration-r1/r11").resolve(strict=True)
    export = candidate_dir(repo / "build").resolve(strict=True)
if args.phase in ("guided-7zip","guided-apk"):
    previous = (repo / "build/android-systemui-after-rollback-r1/patched-r2").resolve(strict=True)
    export = (repo / ("build/"+args.phase+"-r1")).resolve(strict=True)
if args.phase == "a4-uninstall":
    previous=(repo/"build/xarchiver-ab-r1/artifacts").resolve(strict=True)
    export=(repo/"build/a4-guided-uninstall-r1/artifacts").resolve(strict=True)
if args.phase == "guided-tablet":
    export = (repo/"build/guided-apk-r1").resolve(strict=True)
if args.phase == "android-cold-launch":
    previous = (repo/"build/guided-apk-r1").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r1").resolve(strict=True)
if args.phase == "android-cold-launch-r2":
    previous = (repo/"build/android-cold-launch-r1").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r2").resolve(strict=True)
if args.phase in ("android-repack","android-bytecode"):
    previous = (repo/"build/android-systemui-after-rollback-r1/patched-r2").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r2").resolve(strict=True)
if args.phase == "android-desktop-wallpaper":
    if args.architectures != ["amd64"]:
        parser.error("The desktop wallpaper candidate applies to amd64")
    previous = (repo/"build/android-cold-launch-r2").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r3").resolve(strict=True)
if args.phase in ("android-pack-ranges", "android-verity-pack"):
    if args.architectures != ["amd64"]: parser.error("Android pack ranges are qualified for amd64")
    previous = (repo/"build/android-cold-launch-r3").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r4").resolve(strict=True)
if args.phase in ("android-qemu-media","android-art-profile"):
    if args.architectures != ["amd64"]: parser.error("QEMU media is qualified for amd64")
    previous = (repo/"build/android-cold-launch-r4").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r5").resolve(strict=True)
if args.phase == "android-launch-readahead":
    if args.architectures != ["amd64"]: parser.error("x86-64 desktop profile required")
    previous = (repo/"build/android-cold-launch-r5").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r6").resolve(strict=True)
if args.phase == "android-boot-art":
    if args.architectures != ["amd64"]: parser.error("x86-64 desktop profile required")
    previous = export = (repo/"build/android-cold-launch-r6").resolve(strict=True)
if args.phase == "android-desktop-handoff":
    if args.architectures != ["amd64"]: parser.error("x86-64 desktop profile required")
    previous = (repo/"build/android-cold-launch-r6").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r7").resolve(strict=True)
if args.phase == "android-services-art":
    if args.architectures != ["amd64"]: parser.error("x86-64 desktop profile required")
    previous = (repo/"build/android-cold-launch-r7").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r8").resolve(strict=True)
if args.phase == "android-fast-pack":
    if args.architectures != ["amd64"]: parser.error("x86-64 desktop profile required")
    previous = (repo/"build/android-cold-launch-r4").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r8").resolve(strict=True)
if args.phase == "android-unlock-event":
    if args.architectures != ["amd64"]: parser.error("x86-64 desktop profile required")
    previous = (repo/"build/android-cold-launch-r8").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r9").resolve(strict=True)
if args.phase == "android-small-blocks":
    if args.architectures != ["amd64"]: parser.error("x86-64 desktop profile required")
    previous = (repo/"build/android-cold-launch-r8").resolve(strict=True)
    export = (repo/"build/android-cold-launch-r10").resolve(strict=True)
if args.phase in ("native-editor-pack","native-editor-root"):
    previous = (repo/"build/android-cold-launch-r9/amd64/cold-r18").resolve(strict=True)
    export = (repo/"build/native-linux-app-r1").resolve(strict=True)
    locks = []
    for arch in sorted(set(args.architectures)):
        lock = (export / f".{arch}.build.lock").open("a")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"Another native package or root build is writing {arch}")
        locks.append(lock)
if args.phase in ("native-net-pack","native-net-root","native-gnumeric-pack","native-gnumeric-root","native-abiword-pack","native-abiword-root","native-drawing-pack","native-drawing-root","native-geany-pack","native-geany-root","native-xarchiver-pack","native-xarchiver-root"):
    app = args.phase.split("-")[1]
    previous = (repo/"build"/{"net":"mousepad-ab-r1", "gnumeric":"net-ab-r1", "abiword":"gnumeric-ab-r1", "drawing":"abiword-ab-r1", "geany":"drawing-ab-r1","xarchiver":"geany-ab-r1"}[app]).resolve(strict=True)
    export = (repo/"build"/f"native-{app}-r1").resolve(strict=True)
    if app=="xarchiver": previous=(previous/"artifacts").resolve(strict=True)
    if app in ("geany","xarchiver"): export=(export/"artifacts").resolve(strict=True)
    if app=="drawing": export=(export/"revision-2").resolve(strict=True)
    locks = []
    for arch in sorted(set(args.architectures)):
        lock = (export/f".{arch}.build.lock").open("a")
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        locks.append(lock)
if args.phase in ("net-ab","gnumeric-ab","abiword-ab","drawing-ab","geany-ab","xarchiver-ab"):
    app=args.phase.split("-")[0]
    previous = (repo/"build"/f"native-{app}-r1").resolve(strict=True)
    if app=="drawing": previous=(previous/"revision-2").resolve(strict=True)
    export = (repo/"build"/f"{app}-ab-r1").resolve(strict=True)
    if app in ("geany","xarchiver"):
        previous=(previous/"artifacts").resolve(strict=True)
        export=(export/"artifacts").resolve(strict=True)
if args.phase == "a4-uninstall-ab":
    previous = (repo/"build/a4-guided-uninstall-r1/artifacts").resolve(strict=True)
    export = (repo/"build/a4-uninstall-ab-r1/artifacts").resolve(strict=True)
if args.phase == "fresh-retention-ab":
    previous = (repo / "build/a4-uninstall-ab-r1/artifacts").resolve(strict=True)
    export = (repo / "build/fresh-retention-ab-r1/artifacts").resolve(strict=True)
if args.phase == "mousepad-ab":
    previous = (repo/"build/native-linux-app-r1").resolve(strict=True)
    export = (repo/"build/mousepad-ab-r1").resolve(strict=True)
builder = workspace / ".zuno-active-vm/nova-builder-overlay2.qcow2"
command = [
    "qemu-system-aarch64", "-machine", "virt,accel=hvf", "-cpu", "host",
    "-smp", "2", "-m", "4200" if args.phase in ("fresh-retention-ab","a4-uninstall-ab","net-ab","gnumeric-ab","abiword-ab","drawing-ab","geany-ab","xarchiver-ab","native-net-pack","native-net-root","native-gnumeric-pack","native-gnumeric-root","native-abiword-pack","native-abiword-root","native-drawing-pack","native-drawing-root","native-geany-pack","native-geany-root","native-xarchiver-pack","native-xarchiver-root","mousepad-ab","native-editor-pack","native-editor-root","android-small-blocks","android-unlock-event","android-fast-pack","android-services-art","android-desktop-handoff","android-boot-art","android-launch-readahead","android-art-profile","android-qemu-media","android-verity-pack","android-pack-ranges","android-desktop-wallpaper","android-bytecode","android-repack","android-cold-launch-r2","android-cold-launch","guided-tablet","guided-apk","guided-7zip", "app-startup-recovery", "android-systemui-package", "notepad-ab-r2", "notepad-state", "notepad-ab", "app-profile", "android-kernel", "android-packages", "android-pack", "app-revise", "app-final", "app-network", "app-modules", "app-initrd", "app-crypto-trace", "app-clean", "app-launch", "app-status", "app-cold", "android-native-pack", "images", "session-gate", "session-arm-probe", "rc2-version", "rc2-desktop-display") else "768",
    "-kernel", str(work / "m3-builder-vmlinuz"),
    "-initrd", str(work / "m3-builder-initrd.img"), "-append",
    "root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3",
    "-drive", f"file={builder},format=qcow2,if=virtio,snapshot=on",
    "-nic", "none", "-monitor", "none", "-nographic",
]
if args.phase in ("android-packages","native-editor-pack","native-net-pack","native-gnumeric-pack","native-abiword-pack","native-drawing-pack","native-geany-pack","native-xarchiver-pack"):
    command[command.index("-nic") + 1] = "user,model=virtio-net-pci"
for name, path, readonly in (("source", repo, True), ("previous", previous, True), ("alpha", export, False)):
    command += ["-virtfs", f"local,path={path},mount_tag={name},security_model=none" +
                (",readonly=on" if readonly else "")]
if args.phase in ("native-editor-pack","native-editor-root"):
    arm_root = (repo/"build/android-cold-launch-r2/arm64/cold-r3").resolve(strict=True)
    command += ["-virtfs",f"local,path={arm_root},mount_tag=arm-root,security_model=none,readonly=on"]
if args.phase in ("rc2-version", "rc2-r3"):
    parent_revision = "managed-alpha-rc2-r2" if args.phase == "rc2-r3" else "managed-alpha-rc2-r1"
    command += ["-virtfs", f"local,path={(repo/'build'/parent_revision).resolve()},mount_tag=rc2-source,security_model=none,readonly=on"]

if args.phase in ("android-fast-pack","android-small-blocks"):
    series = "android-cold-launch-r9" if args.phase == "android-small-blocks" else "android-cold-launch-r7"
    root_dir = (repo/"build"/series).resolve(strict=True)
    command += ["-virtfs", f"local,path={root_dir},mount_tag=fast-root,security_model=none,readonly=on"]
if args.phase == "guided-apk":
    command += ["-virtfs",f"local,path={(repo/'build/guided-7zip-r1').resolve()},mount_tag=seven,security_model=none,readonly=on"]
if args.phase == "app-profile":
    for source in ("m11-quiet-amd64/zunoos-m8-thinkpad-bios.img", "m11-final-arm64/rootfs.ext4"):
        command.extend(["-drive", f"file={(repo/'build'/source).resolve(strict=True)},format=raw,if=virtio,readonly=on"])

with args.log.open("xb") as log:
    guest = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=log, stderr=log)

    def wait(pattern, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            match = re.search(pattern, args.log.read_bytes())
            if match is not None:
                return match
            if guest.poll() is not None:
                break
            time.sleep(0.5)
        raise RuntimeError(f"builder did not reach {pattern!r}; see {args.log}")

    try:
        wait(b"root@", 90)
        commands = [
            "mountpoint -q /proc || mount -t proc proc /proc",
            "mountpoint -q /sys || mount -t sysfs sysfs /sys",
            "mkdir -p /mnt/zuno /mnt/previous /alpha",
            "mount -t 9p -o trans=virtio,version=9p2000.L,ro source /mnt/zuno",
            "mount -t 9p -o trans=virtio,version=9p2000.L,ro previous /mnt/previous",
            "mount -t 9p -o trans=virtio,version=9p2000.L alpha /alpha",
            "modprobe loop",
            "(mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc)",
            "(test -e /proc/sys/fs/binfmt_misc/qemu-x86_64 || cat /usr/lib/binfmt.d/qemu-x86_64.conf > /proc/sys/fs/binfmt_misc/register)",
        ]
        if args.phase == "guided-apk":
            commands += ["mkdir -p /mnt/7zip", "mount -t 9p -o trans=virtio,version=9p2000.L,ro seven /mnt/7zip"]
        if args.phase in ("rc2-version", "rc2-r3"):
            mode = "display-ready" if args.phase == "rc2-r3" else "correct-version"
            commands += [
                "mkdir /mnt/rc2-source",
                "mount -t 9p -o trans=virtio,version=9p2000.L,ro rc2-source /mnt/rc2-source",
            ]
            commands.extend(f"bash /mnt/zuno/scripts/build-managed-alpha-rc2.sh {arch} {mode}"
                            for arch in args.architectures)
        elif args.phase in ("native-net-pack","native-net-root","native-gnumeric-pack","native-gnumeric-root","native-abiword-pack","native-abiword-root","native-drawing-pack","native-drawing-root","native-geany-pack","native-geany-root","native-xarchiver-pack","native-xarchiver-root"):
            commands.extend(f"bash /mnt/zuno/scripts/build-native-editor.sh {arch} {args.phase}" for arch in args.architectures)
        elif args.phase in ("net-ab","gnumeric-ab","abiword-ab","drawing-ab","geany-ab","xarchiver-ab"):
            commands.extend(f"bash /mnt/zuno/scripts/build-notepad-ab.sh {arch} {app}" for arch in args.architectures)
        elif args.phase == "fresh-retention-ab":
            for arch in args.architectures:
                commands.append(f"bash /mnt/zuno/scripts/build-notepad-ab.sh {arch} fresh-retention")
                commands.append(f"bash /mnt/zuno/scripts/audit-notepad-bundle.sh {arch} before-signing")
        elif args.phase == "a4-uninstall-ab":
            commands.extend(f"bash /mnt/zuno/scripts/build-notepad-ab.sh {arch} a4-uninstall" for arch in args.architectures)
        elif args.phase == "mousepad-ab":
            commands.extend(f"bash /mnt/zuno/scripts/build-notepad-ab.sh {arch} mousepad" for arch in args.architectures)
        elif args.phase == "android-desktop-wallpaper":
            commands.append("bash /mnt/zuno/scripts/build-android-desktop-wallpaper.sh")
        elif args.phase in ("native-editor-pack","native-editor-root"):
            commands += ["mkdir -p /mnt/arm-root","mount -t 9p -o trans=virtio,version=9p2000.L,ro arm-root /mnt/arm-root"]
            architectures = sorted(args.architectures) if args.phase == "native-editor-root" else args.architectures
            commands.extend(f"bash /mnt/zuno/scripts/build-native-editor.sh {arch} {args.phase}" for arch in architectures)
        elif args.phase in ("android-fast-pack","android-small-blocks"):
            compression = "lz4-16k" if args.phase == "android-small-blocks" else "lz4"
            commands.extend(["mkdir -p /mnt/fast-root", "mount -t 9p -o trans=virtio,version=9p2000.L,ro fast-root /mnt/fast-root", f"bash /mnt/zuno/scripts/build-android-qemu-media.sh {compression}"])
        elif args.phase == "android-unlock-event":
            commands.append("bash /mnt/zuno/scripts/build-android-cold-launch.sh amd64 cold-r17 cold-r18")
        elif args.phase == "android-services-art":
            commands.append("bash /mnt/zuno/scripts/build-android-cold-launch.sh amd64 cold-r15 cold-r16")
        elif args.phase == "android-desktop-handoff":
            commands.append("bash /mnt/zuno/scripts/build-android-cold-launch.sh amd64 cold-r13 cold-r15")
        elif args.phase == "android-boot-art":
            commands.append("bash /mnt/zuno/scripts/build-android-cold-launch.sh amd64 cold-r12 cold-r13")
        elif args.phase == "android-launch-readahead":
            commands.append("bash /mnt/zuno/scripts/build-android-cold-launch.sh amd64 cold-r11 cold-r12")
        elif args.phase == "android-art-profile":
            commands.append("bash /mnt/zuno/scripts/build-android-cold-launch.sh amd64 cold-r9 cold-r11")
        elif args.phase == "android-qemu-media":
            commands.append("bash /mnt/zuno/scripts/build-android-qemu-media.sh")
        elif args.phase == "android-verity-pack":
            commands.append("bash /mnt/zuno/scripts/build-android-verity-pack.sh")
        elif args.phase == "android-pack-ranges":
            commands.append("bash /mnt/zuno/scripts/build-android-pack-ranges.sh")
        elif args.phase == "android-bytecode":
            commands.extend(f"bash /mnt/zuno/scripts/repack-android-cold-profile.sh {arch} bytecode" for arch in args.architectures)
        elif args.phase == "android-cold-launch-r2":
            commands.extend(f"bash /mnt/zuno/scripts/build-android-cold-launch.sh {arch} cold-r2 cold-r3" for arch in args.architectures)
        elif args.phase == "notepad-audit-r2":
            commands.extend(f"bash /mnt/zuno/scripts/audit-notepad-bundle.sh {arch} r2" for arch in args.architectures)
        elif args.phase == "notepad-ab-r2":
            commands.extend(f"bash /mnt/zuno/scripts/build-notepad-ab.sh {arch} r2" for arch in args.architectures)
        elif args.phase == "app-cold":
            commands.extend(f"bash /mnt/zuno/scripts/package-app-launch.sh {arch} cold" for arch in args.architectures)
        elif args.phase == "app-status":
            commands.extend(f"bash /mnt/zuno/scripts/package-app-launch.sh {arch} status" for arch in args.architectures)
        elif args.phase == "app-network":
            for arch in args.architectures:
                commands.extend([f"bash /mnt/zuno/scripts/build-android-profile-kernel.sh {arch} network",
                                 f"bash /mnt/zuno/scripts/package-android-network-profile.sh {arch}"])
        elif args.phase == "android-native-pack":
            commands.extend(f"bash /mnt/zuno/scripts/build-android-app-pack.sh {arch} native" for arch in args.architectures)
        elif args.phase in ("rescue-work", "rc2-rescue-work"):
            for arch in args.architectures:
                path = f"/alpha/{arch}/signed-rescue-work.img"
                commands.append(
                    f"(umask 077; test ! -e {path} && truncate -s 8G {path} && "
                    f"mkfs.ext4 -q -F -m0 -L ZUNOWORK {path} && sync -f {path})"
                )
        else:
            script = {
                "app-startup-recovery": "build-rollback-android-launcher.sh",
                "android-systemui-audit": "inspect-android-systemui.sh",
                "android-systemui-package": "package-android-systemui-image.sh",
                "android-repack": "repack-android-cold-profile.sh",
                "android-cold-launch": "build-android-cold-launch.sh",
                "guided-tablet": "build-guided-tablet.sh",
                "guided-apk": "build-guided-apk.sh",
                "a4-uninstall": "build-a4-uninstall.sh",
                "guided-7zip": "build-guided-7zip.sh",
                "app-profile": "build-desktop-app-profile.sh",
                "android-kernel": "build-android-profile-kernel.sh",
                "android-pack": "build-android-app-pack.sh",
                "app-revise": "revise-app-profile.sh",
                "app-final": "finalize-app-profile.sh",
                "app-modules": "build-matched-app-modules.sh",
                "app-initrd": "repair-app-initrd.sh",
                "app-crypto-trace": "trace-app-early-crypto.sh",
                "app-clean": "build-clean-app-profile.sh",
                "app-launch": "package-app-launch.sh",
                "android-packages": "build-android-profile-packages.sh",
                "images": "build-managed-alpha.sh",
                "notepad-ab": "build-notepad-ab.sh",
                "notepad-state": "grow-notepad-state.sh",
                "notepad-audit": "audit-notepad-bundle.sh",
                "qa": "prepare-managed-alpha-qa.sh",
                "seal": "seal-managed-alpha-rescue.sh",
                "signed-audit": "audit-managed-alpha-signed.sh",
                "package-prep": "prepare-managed-alpha-package-qa.sh",
                "session-gate": "build-alpha-session-gate.sh",
                "session-arm-probe": "build-alpha-session-arm-probe.sh",
                "rc2": "build-managed-alpha-rc2.sh",
                "rc2-auth-boot": "prepare-rc2-authorization-boot.sh",
                "rc2-seal": "seal-managed-alpha-rescue.sh",
                "rc2-r3-seal": "seal-managed-alpha-rescue.sh",
                "rc2-r2-seal": "seal-managed-alpha-rescue.sh",
                "rc2-r2-inventory": "collect-rc2-r2-inventory.sh",
                "rc2-desktop-audit": "audit-rc2-desktop-display.sh",
                "rc2-desktop-display": "build-rc2-desktop-display-fix.sh",
            }[args.phase]
            commands.extend(f"bash /mnt/zuno/scripts/{script} {arch}" for arch in args.architectures)
        guest.stdin.write((" && ".join(commands) + "\nprintf 'ALPHA_BUILD_STATUS_%s\\n' \"$?\"\n").encode())
        guest.stdin.flush()
        result = wait(rb"(?:\r|\n)ALPHA_BUILD_STATUS_([0-9]+)\r?\n", 2400)
        if result.group(1) != b"0":
            raise RuntimeError(f"builder failed; see {args.log}")
    finally:
        if guest.poll() is None:
            guest.terminate()
            guest.wait(timeout=20)
