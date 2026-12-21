"""Reconcile the desktop wallpaper boot setting, cold-launch measurements and persisted notes."""
from functools import lru_cache
import hashlib
import json
import re
import runpy
from pathlib import Path
from statistics import median

checks = runpy.run_path(str(Path(__file__).with_name("report-android-cold-launch.py")))
# The same immutable release root is checked by several independent receipts.
checks["verify"].__globals__["sha"] = lru_cache(maxsize=None)(checks["sha"])
build = checks["BUILD"]
out = build / "android-cold-launch-r3"
prior = build / "android-cold-launch-r2"


def load(path):
    return json.loads(path.read_bytes())


def checked_run(arch, label, cores):
    case = out / arch / label
    row = checks["verify"](arch, label, out, expected_vcpus=cores)
    lines = (case / "android-boot-timing.txt").read_text()
    def millis(tag):
        match = re.search(r" I "+tag+r": (\d+)\b", lines)
        return int(match[1]) if match else None
    start, finish = millis("boot_progress_enable_screen"), millis("wm_boot_animation_done")
    row["screen_enable_interval_s"] = round((finish-start)/1000, 3) if start and finish else None
    if row["image"] == "cold-r7":
        receipt = load(case / "pass.json")
        assert receipt["android_wait_for_wallpaper"] is False and receipt["waydroid_loaded_shipped_bytecode"]
        assert (case / "wallpaper-config.txt").read_text().strip() == "false"
    return row


def run():
    controls = [checked_run("amd64", f"four-core-{i}", 4) for i in (1, 2)]
    candidates = [checked_run("amd64", f"product-wallpaper-{i}", 4) for i in (1, 2)]
    arm = checked_run("arm64", "arm-idle", 2)
    concurrent_arm = checked_run("arm64", "arm-check", 2)
    other = []
    for label, cores in (("two-core-1", 2), ("four-core-diagnostic", 4), ("eight-core-1", 8), ("eight-core-2", 8)):
        if (out / "amd64" / label / "pass.json").is_file():
            other.append(checked_run("amd64", label, cores))
    trace = (out / "amd64/four-core-diagnostic/window-boot.txt").read_text()
    assert "haveApp=true haveWall=false wallEnabled=true haveKeyguard=true" in trace
    assert "BOOT TIMEOUT: forcing display enabled" in trace
    rows = controls + candidates + [arm, concurrent_arm] + other
    assert len({row["boot_id"] for row in rows}) == len(rows)
    old_runs = [checks["verify"]("amd64", f"bytecode-{i}", prior) for i in (1, 2)]
    def midpoint(group):
        return median(row["verified_window_s"] for row in group)
    historical, control, after = map(midpoint, (old_runs, controls, candidates))
    assert abs(historical-load(prior / "verified-results.json")["candidate_median_s"]) < 0.00001
    old_dir, new_dir = prior / "amd64/cold-r5", out / "amd64/cold-r7"
    sizes = {}
    for name in ("root.squashfs", "android.squashfs"):
        sizes[name] = [ (d/name).stat().st_size for d in (old_dir, new_dir) ]
        for d in (old_dir, new_dir):
            pinned = dict(line.split()[::-1] for line in (d/"artifacts.sha256").read_text().splitlines())
            with (d/name).open("rb") as f:
                assert hashlib.file_digest(f, "sha256").hexdigest() == pinned[name]
    data = dict(reference_median_s=historical, same_session_control_median_s=control, candidate_median_s=after,
                reduction_vs_reference_s=round(historical-after, 2), reduction_vs_control_s=round(control-after, 2),
                media_bytes_before_after=sizes, runs=rows, physical_arm64="pending")
    report = [
        "ZunoOS Android cold startup and tablet persistence in QEMU",
        "",
        f"Four-vCPU x86-64 median from the desktop icon click to the verified tablet window: {after:.2f} s.",
        f"Previous baseline {historical:.2f} s. Difference {historical-after:.2f} s ({(historical-after)*100/historical:.1f}% faster).",
        f"Fresh four-vCPU control {control:.2f} s. Difference {control-after:.2f} s ({(control-after)*100/control:.1f}% faster).",
        "",
        "Controlled runs",
        "Run | host click to checked window (s) | guest icon to tablet resize (s) | Android screen-enable interval (s) | tablet (dp)",
    ]
    for row in controls+candidates+[arm]:
        dp = row["app_dp"]
        report.append(f"{row['arch']} {row['label']} | {row['verified_window_s']:.2f} | {row['tablet_launch_s']:.2f} | {row['screen_enable_interval_s']} | {dp['width']} × {dp['height']}")
    report += ["", "Change",
        "Android's Window Manager trace showed the app and keyguard drawn with no Android wallpaper window. At the previous setting Android then reached the 30-second boot timeout. The x86-64 QEMU desktop already draws the ZunoOS wallpaper.",
        "The engineering Android media includes a resource-only overlay. The desktop startup service selects it on x86-64 QEMU for desktop/tablet form factors. It changes config_checkWallpaperAtBoot to false. Both revised boots checked this effective value and confirmed that config_enableWallpaperService remains true.",
        "Both candidates use the same APK, integrity checks, saved installation, four vCPUs, 4096 MiB, Q35 TCG and 1024 × 768 display as the x86-64 controls. ARM64 uses its existing cold-r3 image with two vCPUs and 3072 MiB under HVF.",
        "", "Persistence and measurement",
        f"The original x86-64 note {candidates[0]['note']} and ARM64 note {arm['note']} were reopened through their respective desktop icons. UI XML confirmed the note text in both the list and adjacent editor on each architecture. Each run used a new guest boot with the original encrypted state UUID.",
        "The Android service was inactive and system_server was absent at the click. The host timer includes foreground activity, tablet configuration and visible display readback. The note was selected and checked after that timer stopped. Host disk caches were allowed to persist. Each x86-64 median uses two boots of the same saved installation, so the timing applies to this host and workload.",
        "", "Engineering footprint"]
    for name, (old, new) in sizes.items():
        report.append(f"{name}: {old:,} to {new:,} bytes ({new-old:+,}).")
    report.append("The first overlay location under /system/overlay left the effective setting true. That build was rejected and is excluded. The tested candidate ships the overlay in the product partition.")
    report += ["", "Exploratory runs (excluded from the four-vCPU medians)"]
    report.append(f"arm-check: {concurrent_arm['verified_window_s']:.2f} s. Verified both note panes while the image builder was active. The arm-idle run is the separate serial regression.")
    for row in other:
        report.append(f"{row['label']}: {row['vcpus']} vCPUs, {row['verified_window_s']:.2f} s.")
    report += ["", "Physical ARM64 testing remains pending. This is an unsigned ZunoOS engineering candidate.",
        "The candidate root and optional Android media are in amd64/cold-r7. Per-boot receipts, guest serial logs, tablet XML, screenshots, Android timing and effective settings are under the architecture and run name."]
    (out/"verified-results.json").write_text(json.dumps(data, indent=2)+"\n")
    (out/"Verification.txt").write_text("\n".join(report)+"\n")
    print("\n".join(report[:5]))

if __name__ == "__main__":
    run()
