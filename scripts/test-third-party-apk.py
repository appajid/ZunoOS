"""Exercise the publisher's Notepad APK in an offline r11 QEMU guest."""
import argparse
import base64
import json
from pathlib import Path
import re
import runpy
import tempfile
import time

from test_desktop import chord

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build/desktop-app-integration-r1"
DESKTOP = runpy.run_path(str(ROOT / "scripts/run-alpha-session-desktop.py"))
APK = "Notepad-3.0.6.apk"
DIGEST = "9184fd374c00d5b1246d0073750e13a9fd759c68fe8e4ba1b73be0c5d2e9b2d0"

def serial_command(log, send, process=None):
    def require_guest():
        if process is not None and process.poll() is not None:
            raise RuntimeError(f'QEMU exited with status {process.returncode} during guest serial command')
    n=0
    def cmd(command, timeout=150, check=True):
        nonlocal n
        n+=1
        tag="ZAPK%04d"%n
        start=len(log)
        # Run the operation once. Only repeat readback if guest log messages interrupt the UART.
        require_guest()
        send("( "+command+" ) >/run/zapk-result 2>&1; printf '\\n"+tag+"DONE=%s!\\n' \"$?\"")
        until=time.monotonic()+timeout
        rc_pattern=tag.encode()+rb"DONE=(\d+)!"
        while time.monotonic()<until:
            done=re.search(rc_pattern,bytes(log[start:]))
            if done:
                break
            require_guest()
            time.sleep(.1)
        else:
            raise TimeoutError(command)
        for attempt in range(4):
            mark=tag+"R"+str(attempt)
            pos=len(log)
            send("printf '\\n"+mark+"|%s!\\n' \"$(base64 -w0 /run/zapk-result)\"")
            end=time.monotonic()+15
            while time.monotonic()<end:
                frame=re.search(mark.encode()+rb"\|([A-Za-z0-9+/=]*)!",bytes(log[pos:]))
                if frame:
                    result=base64.b64decode(frame[1],validate=True).decode(errors="replace").strip()
                    if check and done[1]!=b"0":
                        raise RuntimeError(f"{command} exited {done[1].decode()}: {result[-800:]}")
                    return result
                require_guest()
                time.sleep(.1)
        raise TimeoutError("Result readback for "+command)
    return cmd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arch", choices=["amd64", "arm64"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    target = (BUILD / "r11" / args.arch).resolve()
    output = args.output.resolve()
    share = output.parent / "media"
    apk = share / APK
    if DESKTOP["sha"](apk) != DIGEST:
        raise ValueError("Unexpected APK digest")
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=args.arch+"-scratch-") as scratch:
        state = Path(scratch) / "android-state.raw"
        with state.open("xb") as f:
            f.truncate(4*1024**3)
        def exercise(phase, q, log, action, wait, login, capture, send, type_text):
            if phase == "greeter":
                wait("root@zunoos:/#")
                action("APK_QA_READY", lambda: send("stty -echo; printf '\\nAPK_QA_''READY\\n'"))
                send("d=/dev/disk/by-id/virtio-zuno-qa-work")
                send("test -b \"$d\" && test \"$(blockdev --getsize64 \"$d\")\" = 4294967296 && ! blkid \"$d\" && mkfs.ext4 -q -m0 \"$d\" && mount \"$d\" /state/zuno-android && chmod 711 /state/zuno-android && echo APK_QA_BLANK_DATA")
                wait("APK_QA_BLANK_DATA")
                send("mkdir -p /run/apk-qa && mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /run/apk-qa && echo "+DIGEST+"  /run/apk-qa/"+APK+" | sha256sum -c && echo APK_QA_MEDIA_OK")
                wait("APK_QA_MEDIA_OK")
                return
            def choose(index):
                q.key("home")
                for _ in range(index):
                    q.key("right")
                q.key("ret")
            action("ZUNO_DESKTOP PAGE id=4", lambda: choose(4))
            choose(9 if args.arch=="amd64" else 5)
            wait(": ZUNO_ANDROID_SETTINGS_REQUESTED\r", timeout=870)
            send("p=$(systemctl show -p MainPID --value zuno-android-settings.service)")
            send("a() { nsenter -t \"$p\" -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env PATH=/system/bin:/system/xbin \"$@\"; }")
            cmd = serial_command(log, send)
            import apk_note_lifecycle as stage
            printk = cmd("cut -f1 /proc/sys/kernel/printk")
            try:
                receipt = stage.run(args.arch, output, cmd, capture)
            finally:
                cmd("dmesg -n "+str(int(printk)))
            q.key("esc")
            (output/"app-checks.json").write_text(json.dumps(receipt,indent=2)+"\n")
        DESKTOP["run"](args.arch,target/"qa-boot.qcow2",Path(scratch)/"guest.qcow2",output,
            image_format="qcow2",authorization=exercise,qa_share=share,
            profile_disks=[(target/"android.squashfs","zuno-droidprofile",True),(state,"zuno-qa-work",False)],
            memory_mib=4096 if args.arch=="amd64" else 3072,
            vcpus=4 if args.arch=="amd64" else 2,shutdown_via_console=True)
    print("APK_LIFECYCLE_COMPLETE",args.arch,flush=True)
if __name__=="__main__":
    main()
