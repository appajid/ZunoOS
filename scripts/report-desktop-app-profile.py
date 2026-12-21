"""Summarize the four guest runs and hash the exact candidate artifacts on HD2."""
import argparse
import hashlib
from functools import cache
import re
import json
from pathlib import Path

build = Path(__file__).resolve().parents[1] / "build/desktop-app-integration-r1"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("revision", choices=("r3","r4","r5","r6","r8","r9","r10","r11"), nargs="?", default="r3")
final = build / parser.parse_args().revision
lines = ["ZunoOS desktop application integration", "", "Unsigned engineering build derived from Managed Alpha 1.3.1 RC2 R3.",
         "The test controller boots a disposable slot A, signs in, and uses the desktop Apps page.",
         "The two optional runtime packs are mounted on demand. The Android profile runs offline.",
         "QEMU guest allocations are 1,024 MiB for Windows and 3,072 MiB for Android.",
         "Physical ARM64 testing remains pending.", ""]
@cache
def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
for arch in ("amd64","arm64"):
    folder = final / arch
    lines.append(arch)
    manifest = folder / "candidate.sha256"
    if manifest.is_file():
        for entry in manifest.read_text().splitlines():
            expected, name = entry.split()
            path = folder / name
            assert digest(path) == expected, path
            lines.append(f"  {name}: {path.stat().st_size:,} bytes ({path.stat().st_size/2**20:.1f} MiB); SHA-256 {expected}")
    baseline = build.parent / "managed-alpha-rc2-r3" / arch / "managed-alpha.squashfs"
    if baseline.is_file() and (folder / "root.squashfs").is_file():
        delta = (folder / "root.squashfs").stat().st_size - baseline.stat().st_size
        lines.append(f"  Compressed core change from signed R3: {delta:+,} bytes")
    for platform, label in (("windows","Notepad++ 8.9.9.1"),("android","Android 13 Settings")):
        evidence = folder / (platform + "-qa")
        status = evidence / (platform + ".json")
        if status.is_file():
            result = json.loads(status.read_text())
            assert result["architecture"] == arch
            assert result["root_sha256"] == digest(folder / "root.squashfs")
            assert result["pack_sha256"] == digest(folder / (platform + ".squashfs"))
            if platform == "android":
                assert result.get("foreground_activity") is True and result.get("session_stopped") is True
                assert result.get("settings_categories_visible") is True
                assert (evidence / "android-screen.txt").is_file()
            else:
                assert result.get("prepare_launch_save_reopen_remove") is True
            runtime = json.loads((evidence / "runtime.json").read_text())
            assert runtime["architecture"] == arch
            assert runtime["serial_sha256"] == digest(evidence / "desktop.serial.log")
            picture = "notepad-reopened" if platform == "windows" else "android-settings"
            assert runtime["screenshots"][picture]["png_sha256"] == digest(evidence / (picture + ".png"))
            boot = folder / "qa-boot.qcow2"
            if boot.exists():
                assert runtime["rescued_input_sha256"] == digest(boot)
            lines.append(f"  {label}: PASS. See {evidence.relative_to(final)}/{status.name}.")
            if "guest_vcpus" in runtime:
                lines.append(f"    QEMU guest: {runtime['guest_vcpus']} virtual CPUs, {runtime['guest_memory_mib']} MiB RAM.")
        else:
            lines.append(f"  {label}: unverified. No completed end-to-end pass record.")
        if platform == "android" and status.is_file():
            serial = (evidence / "desktop.serial.log").read_text(errors="replace")
            memory = re.search(r"MemoryCurrent=(\d+)",serial)
            data = re.search(r"(?m)^(\d+)\s+/state/zuno-android$",serial)
            item = 9 if arch == "amd64" else 5
            accepted = re.search(r"\[\s*([0-9.]+)\] [^\n]*ZUNO_M106 ACTIVATE page=4 item="+str(item)+r"\b",serial)
            launch = re.search(r"\[\s*([0-9.]+)\] start-android-settings\[\d+\]: ZUNO_ANDROID_SETTINGS_REQUESTED",serial)
            if accepted and launch:
                elapsed = float(launch[1]) - float(accepted[1])
                lines.append(f"    First activation to Android Settings launch request: {elapsed:.1f} s on this QEMU run, including pack verification and Android startup.")
            if memory and data:
                lines.append(f"    With Settings visible: service memory.current {int(memory[1])/2**20:.1f} MiB (includes charged page cache); host-visible app-state directory {data[1]} KiB.")
            samples = re.findall(r"(?m)^MemAvailable:\s+(\d+) kB$",serial)
            if len(samples) == 2:
                lines.append(f"    Guest MemAvailable before Android / with Settings open: {samples[0]} / {samples[1]} KiB.")
        if platform == "windows" and status.is_file():
            serial = (evidence / "desktop.serial.log").read_text(errors="replace")
            samples = re.findall(r"MemAvailable:\s+(\d+) kB",serial)
            prefix = re.search(r"(?m)^(\d+)\s+/state/zuno-notepad/prefix$",serial)
            if len(samples) == 2 and prefix:
                lines.append(f"    Guest MemAvailable before prepare / with editor open: {samples[0]} / {samples[1]} KiB. Prefix disk use: {prefix[1]} KiB.")
            begin = re.search(r"\[\s*([0-9.]+)\] zuno-compat\[\d+\]: M11_PREFIX_BEGIN",serial)
            ready = re.search(r"\[\s*([0-9.]+)\] zuno-compat\[\d+\]: M11_PREPARED",serial)
            if begin and ready:
                seconds = float(ready[1]) - float(begin[1])
                lines.append(f"    First-time Wine prefix preparation: {seconds:.1f} s, one QEMU run. This excludes pack mounting and application launch.")
        if (evidence / "desktop.serial.log").is_file():
            lines.append(f"    Serial transcript: {evidence.relative_to(final)}/desktop.serial.log")
    lines.append("")
two_cpu_log = final / "amd64/android-qa-two-vcpus/desktop.serial.log"
if two_cpu_log.exists():
    lines += ["x86-64 Android on two software-emulated CPUs: FAILED. The cold startup ended before the app opened.",
              f"Log: {two_cpu_log.relative_to(final)}", ""]
lines.extend(["Windows acceptance checks: create a private Wine prefix, install the portable PE application, launch from Apps,",
              "type and save text, close and reopen the document, remove the prefix and verify the saved text survives.",
              "ARM64 uses the ARM64 Windows executable. Cross-ISA translation and other Windows apps remain unqualified.",
              "Android acceptance checks: launch the distribution's Settings package, verify the resumed activity, capture",
              "its desktop window, stop the runtime and verify system_server exits. Third-party APKs remain unqualified.",
              "The optional runtime data lives on separate disposable ext4 QA disks (2 GiB Windows, 4 GiB Android).",
              "The test does not qualify the capacity of an installed user's state partition or signed A/B and rescue.",
              "Runtime packs are architecture-specific. Supply them as read-only virtio drives with serials zuno-winprofile",
              "and zuno-droidprofile or as root-owned, mode 0400 files in /state/compat-media (mode 0700).",
              "Desktop path: Apps > Prepare editor, then Open editor; Apps > Android Settings requests the Android app.",
              "Full run and acceptance definitions: scripts/test-desktop-app-profile.py in the ZunoOS source tree."])
(final / "Verification.txt").write_text("\n".join(lines)+"\n")
