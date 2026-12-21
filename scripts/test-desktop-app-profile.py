"""Exercise an unsigned R3-derived application profile using disposable QA disks."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import time

from test_desktop import chord

ROOT = Path(__file__).resolve().parents[1]
V = runpy.run_path(str(ROOT / "scripts/run-rc2-version.py"))
D = V["DESKTOP"]
BUILD = ROOT / "build/desktop-app-integration-r1"

def main(arch, output, platform, probe, revision, diagnose=False, trace=False):
    candidate = (BUILD if revision == "r1" else BUILD / revision) / arch
    android_pack = (candidate if revision in ("r3","r4","r5","r6","r8","r9","r10","r11") else BUILD / arch) / "android.squashfs"
    source = V["RC1"] / arch / "fresh-installed.img"
    with tempfile.TemporaryDirectory(prefix="zuno-app-qa-", dir=BUILD) as temp:
        scratch = Path(temp)
        slots = V["SIGNED"]["seed_slots"](arch, scratch)
        slots.chmod(0o600)
        V["write_slot_a"](source, candidate / "root.squashfs", slots, scratch)
        android = platform == "android"
        app_state = "/state/zuno-android" if android else "/state/zuno-notepad"
        state = scratch / "blank-app-work.raw"
        with state.open("xb") as stream:
            stream.truncate((4 if android else 2) * 1024**3)
        def exercise(phase, q, log, action, wait, login, capture, send, type_text):
            if phase == "greeter":
                wait("root@zunoos:/#")
                action("APP_QA_SHELL", lambda: send("stty -echo; printf '\\nAPP_QA_''SHELL\\n'"))
                send("uname -r; grep -w binder /proc/filesystems; ls -l /dev/disk/by-id/virtio-zuno-*")
                action("APP_QA_BINDER_OK", lambda: send("mkdir /run/test-binder && mount -t binder binder /run/test-binder && test -c /run/test-binder/binder-control && umount /run/test-binder && echo APP_QA_BINDER_OK"))
                # Only the new, blank disk with this QEMU serial is formatted. The encrypted system fixture is read via a disposable overlay.
                action("APP_QA_SPACE_READY", lambda: send(f"d=/dev/disk/by-id/virtio-zuno-qa-work; test -b \"$d\" && test \"$(blockdev --getsize64 \"$d\")\" = {state.stat().st_size} && ! blkid \"$d\" && mkfs.ext4 -q -m0 \"$d\" && mount \"$d\" {app_state} && chown {0 if android else 985}:{0 if android else 985} {app_state} && chmod {711 if android else 700} {app_state} && echo APP_QA_SPACE_READY"))
                if probe and not android:
                    action("APP_QA_PROBE_READY", lambda: send("mkdir /run/rc2-qa && mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /run/rc2-qa && mkdir -p /run/systemd/system/zuno-notepad@prepare.service.d && printf '[Service]\\nExecStopPost=/bin/sh /run/rc2-qa/wine-diagnose\\n' >/run/systemd/system/zuno-notepad@prepare.service.d/test.conf && systemctl daemon-reload && echo APP_QA_PROBE_READY"))
                if probe and android:
                    action("APP_QA_PROBE_READY", lambda: send("mkdir /run/rc2-qa && mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /run/rc2-qa && mkdir -p /run/systemd/system/zuno-android-settings.service.d && printf '[Service]\\nDelegate=yes\\nExecStart=\\nExecStart=/bin/sh /run/rc2-qa/android-probe\\n' >/run/systemd/system/zuno-android-settings.service.d/test.conf && systemctl daemon-reload && echo APP_QA_PROBE_READY"))
                return
            send("grep MemAvailable /proc/meminfo; systemctl is-active zuno-windows-pack.service")
            def choose(index):
                q.key("home")
                for _ in range(index):
                    q.key("right")
                q.key("ret")
            legacy = 4 if arch == "amd64" else 0
            action("ZUNO_DESKTOP PAGE id=4", lambda: choose(4))
            if android:
                choose(legacy+5)
                if trace and arch == "amd64":
                    send("(sleep 62; p=$(systemctl show -p MainPID --value zuno-android-settings.service); nsenter -t \"$p\" -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/logcat -b events -b crash -v brief | grep --line-buffered -iE 'watchdog|am_crash|am_anr|boot_progress|boot_complete|fatal exception|fatal signal|abort message') &")
                if diagnose:
                    send("sleep 42; p=$(systemctl show -p MainPID --value zuno-android-settings.service); a() { timeout 12 nsenter -t $p -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/$@; }; a getprop sys.boot_completed; a getprop vold.decrypt; a am get-started-user-state 0; a cmd package resolve-activity --brief -a android.settings.SETTINGS; a am start -W -a android.settings.SETTINGS; sleep 6; a dumpsys activity activities | grep -E 'topResumedActivity|mResumedActivity' | head; a dumpsys user | grep -iE 'state|unlock' | head -20; a logcat -d -s UserController:V StorageManagerService:V ActivityTaskManager:I WindowManager:I vold:E Zygote:E AndroidRuntime:E | tail -75; echo APP_FRAMEWORK_DIAG_DONE")
                    wait("APP_FRAMEWORK_DIAG_DONE", timeout=200)
                    capture("android-intent-diagnostic")
                    raise RuntimeError("Android intent diagnostic completed")
                if trace:
                    send("(sleep 55; tail -45 /state/zuno-android/waydroid.log; p=$(systemctl show -p MainPID --value zuno-android-settings.service); nsenter -t $p -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/getprop sys.boot_completed; nsenter -t $p -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/logcat -b all -d -t 120; dmesg | tail -28; echo ANDROID_DIAG_SNAPSHOT) &")
                    send("(sleep 100; p=$(systemctl show -p MainPID --value zuno-android-settings.service); a() { nsenter -t $p -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/$@; }; a getprop sys.boot_completed; a getprop init.svc.surfaceflinger; a getprop init.svc.zygote; a getprop ro.hardware.egl; a logcat -b crash -d -t 80; a logcat -d -t 900 | grep -iE 'hwcomposer|wayland|gralloc|fatal signal|surfaceflinger|eglDisplay' | tail -40; tail -35 /state/zuno-android/waydroid.log; echo ANDROID_SECOND_SNAPSHOT) &")
                    send("(sleep 145; p=$(systemctl show -p MainPID --value zuno-android-settings.service); a() { timeout 8 nsenter -t $p -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/$@; }; echo ANDROID_FRAMEWORK_DIAGNOSTIC; a getprop init.svc.netd; a getprop init.svc.zygote; a getprop sys.boot_completed; a service check activity; a service check package; a cmd package path com.android.settings; a logcat -b system -b main -d -s AndroidRuntime:E SystemServer:W netd:E ActivityManager:E Zygote:E PackageManager:W | tail -60; echo ANDROID_FRAMEWORK_DIAGNOSTIC_END) &")
                    if arch == "amd64":
                        send("(sleep 420; p=$(systemctl show -p MainPID --value zuno-android-settings.service); a() { timeout 10 nsenter -t $p -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/$@; }; echo ANDROID_COLD_STATE; a getprop sys.boot_completed; a getprop init.svc.bootanim; a am get-started-user-state 0; a dumpsys activity activities | grep topResumedActivity | head -1; a logcat -b system -d -s SystemServerTiming:I UserController:I SystemServer:E AndroidRuntime:E | tail -20; echo ANDROID_COLD_STATE_END) &")
                    send("sleep 15; systemctl status --no-pager -l zuno-android-settings.service zuno-android-pack.service; journalctl -b -n 25 -u zuno-android-settings.service -u zuno-android-pack.service --no-pager")
                wait(": ZUNO_ANDROID_SETTINGS_REQUESTED\r", timeout=840)
                send('p=$(systemctl show -p MainPID --value zuno-android-settings.service); for i in $(seq 1 75); do timeout 5 nsenter -t "$p" -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/dumpsys activity activities | grep -E "(topResumedActivity|mResumedActivity|ResumedActivity).*com[.]android[.]settings/" | grep -vi FallbackHome && { echo APP_QA_ANDROID_FOREGROUND; break; }; sleep 1; done')
                wait("APP_QA_ANDROID_FOREGROUND", timeout=90)
                frame = scratch / "screen.ppm"
                visible = False
                for attempt in range(20):
                    q.execute("screendump", {"filename":str(frame)})
                    labels = subprocess.check_output(["tesseract",str(frame),"stdout","--psm","11"],
                                                     stderr=subprocess.DEVNULL, text=True).lower()
                    sections = ("network & internet","connected devices","notifications","battery","storage","wallpaper & style")
                    if sum(label in labels for label in sections) >= 2:
                        (output / "android-screen.txt").write_text(labels)
                        visible = True
                        break
                    if attempt == 10:
                        chord(q, "alt", "tab")
                    time.sleep(2)
                capture("android-settings")
                if not visible:
                    raise RuntimeError("Settings categories were absent from the QEMU desktop scanout")
                action("APP_QA_ANDROID_MEASURED", lambda: send("grep MemAvailable /proc/meminfo; systemctl show --property=MemoryCurrent zuno-android-settings.service; du -sk /state/zuno-android; echo APP_QA_ANDROID_MEASURED"))
                chord(q,"alt","tab")
                choose(legacy+6)
                action("APP_QA_ANDROID_STOPPED", lambda: send('for i in $(seq 1 40); do if ! systemctl is-active --quiet zuno-android-settings.service && ! grep -lx system_server /proc/[0-9]*/comm >/dev/null 2>&1; then echo APP_QA_ANDROID_STOPPED; break; fi; sleep 1; done'))
                q.key("esc")
                return
            choose(legacy)
            send("sleep 5; systemctl status --no-pager -l zuno-notepad@prepare.service zuno-windows-pack.service; journalctl -b -u zuno-notepad@prepare.service -n 15 --no-pager")
            wait("M11_PREPARED", timeout=260)
            choose(legacy+1)
            wait("M11_GUI_LAUNCH", timeout=90)
            action("APP_QA_PE_RUNNING", lambda: send("for i in $(seq 1 60); do if grep -il 'notepad[+][+]\\.exe' /proc/[0-9]*/maps 2>/dev/null | grep -q .; then echo APP_QA_PE_RUNNING; break; fi; sleep 1; done"))
            time.sleep(8 if arch == "arm64" else 18)
            capture("notepad")
            chord(q, "ctrl", "end")
            type_text("ZunoOS profile check")
            chord(q, "ctrl", "s")
            action("APP_QA_WINDOWS_SAVED", lambda: send("for i in $(seq 1 15); do grep -Fq 'ZunoOS profile check' /state/zuno-notepad/work/seed.txt && { echo APP_QA_WINDOWS_SAVED; break; }; sleep 1; done"))
            send("grep MemAvailable /proc/meminfo; du -sk /state/zuno-notepad/prefix")
            chord(q, "alt", "f4")
            wait("M11_GUI_EXIT", timeout=90)
            choose(legacy+1)
            wait("M11_GUI_LAUNCH", count=2, timeout=90)
            time.sleep(6 if arch == "arm64" else 15)
            capture("notepad-reopened")
            chord(q, "alt", "f4")
            wait("M11_GUI_EXIT", count=2, timeout=90)
            choose(legacy+3)
            wait("M11_PROFILE_REMOVED", timeout=90)
            action("APP_QA_WINDOWS_REMOVED", lambda: send("test ! -e /state/zuno-notepad/prefix && grep -Fq 'ZunoOS profile check' /state/zuno-notepad/work/seed.txt && echo APP_QA_WINDOWS_REMOVED"))
            q.key("esc")
        disks = [((android_pack if android else candidate / "windows.squashfs"), "zuno-droidprofile" if android else "zuno-winprofile", True), (state, "zuno-qa-work", False)]
        D["run"](arch, slots, scratch / "run.qcow2", output, authorization=exercise,
                 image_format="qcow2", profile_disks=disks, qa_share=ROOT / "config/app-profiles" if probe else None,
                 memory_mib=3072 if android else 1024, vcpus=4 if android and arch == "amd64" else 2)
        if not android and revision in ("r4","r5","r6","r8","r9","r10","r11"):
            # slots was opened as a read-only backing file by the disposable run overlay.
            # Preserve the exact bootable input for local QA, with its original backing chain.
            target = candidate / "qa-boot.qcow2"
            if not target.exists():
                slots.replace(target)
    if android:
        (output / "android.json").write_text(json.dumps({"architecture":arch, "app":"com.android.settings",
            "foreground_activity":True, "settings_categories_visible":True, "session_stopped":True, "root_sha256":D["sha"](candidate / "root.squashfs"),
            "pack_sha256":D["sha"](android_pack), "physical_arm64":"pending"},indent=2)+"\n")
        return
    result = {"architecture": arch, "profile": "Notepad++ 8.9.9.1", "prepare_launch_save_reopen_remove": True,
              "root_sha256": D["sha"](candidate / "root.squashfs"), "pack_sha256": D["sha"](candidate / "windows.squashfs"),
              "physical_arm64": "pending", "guest_ram_mib": 1024}
    (output / "windows.json").write_text(json.dumps(result, indent=2) + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arch", choices=("amd64","arm64"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--platform", choices=("windows","android"), default="windows")
    parser.add_argument("--probe",action="store_true")
    parser.add_argument("--revision",choices=("r1","r2","r3","r4","r5","r6","r7","r8","r9","r10","r11"),default="r1")
    parser.add_argument("--diagnose", action="store_true")
    parser.add_argument("--trace", action="store_true", help="Collect additional Android startup diagnostics")
    opts = parser.parse_args()
    main(opts.arch, opts.output, opts.platform, opts.probe, opts.revision, opts.diagnose, opts.trace)
