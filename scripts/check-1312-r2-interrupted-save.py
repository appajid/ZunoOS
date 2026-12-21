"""Cut guest power after an acknowledged Personal file save, then reopen it."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess

from test_desktop import chord

scripts = Path(__file__).resolve().parent
native = runpy.run_path(str(scripts / "check-1312-r2-files.py"))
session = native["session"]
release, require = session["release"], session["require"]
bulk = release["package"].parent / "ZunoOS-1312-r2-interrupted-save"
reports = release["evidence"] / "interrupted-file-save"
first = ("copper.txt", "Copper lantern before interruption")
second = ("birch.txt", "Birch leaves after recovery")


def save(ui, name, body):
    chord(ui.q, "ctrl", "n")
    ui.type_text(name)
    ui.q.key("tab")
    ui.type_text(body)
    ui.event("FILE_ACTION kind=5 ok=1", lambda: chord(ui.q, "ctrl", "s"))


def preview(ui, name, body):
    chord(ui.q, "ctrl", "f")
    ui.event(f"SEARCH bytes={len(name)} matches=1", lambda: ui.type_text(name))
    ui.q.key("ret")
    ui.event(f"DOCUMENT_OPEN bytes={len(body)}", lambda: ui.q.key("ret"))
    native["check_preview"](ui, body, name[:-4])
    chord(ui.q, "ctrl", "f")
    ui.q.key("esc")


def test(arch, attempt, *, version="1.3.12", location=None, source=None, expected=None, payload_bytes=0):
    disk_root, report_root = location or (bulk, reports)
    expected = expected or session["authenticated_slot_b_digest"](arch)
    directory = disk_root / arch
    directory.mkdir(parents=True, exist_ok=True)
    out = report_root / arch
    out.mkdir(parents=True, exist_ok=True)
    parent = str(source or session["bulk"] / arch / "session-1")
    for stage in ("cut", "recover", "confirm"):
        label = f"{stage}-{attempt}"

        def workflow(ui):
            native["show_files"](ui)
            if stage == "cut":
                save(ui, *first)
                return
            preview(ui, *first)
            if stage == "recover":
                save(ui, *second)
                ui.q.key("esc")
            else:
                preview(ui, *second)
            ui.q.key("esc")

        session["desktop"]["exercise"](arch, "desktop", label, parent, "reboot", location=(disk_root, report_root),
            workflow=workflow, expected_slot="B", expected_version=version, memory_mib=1024,
            cut_after_workflow=(stage == "cut"))
        trace = (out / label / "boot.log").read_text()
        require(trace.count("GRUB_SELECT slot=") == 1 and f"HEALTHY slot=B version={version}" in trace
                and "HEALTH_FAILED" not in trace and "Kernel panic" not in trace, "Expected healthy B")
        require(("reboot: Power down" in trace) == (stage != "cut"), "Unexpected shutdown state")
        if stage == "cut":
            require("FILE_ACTION kind=5 ok=1" in trace, "Missing save acknowledgement")
        print(arch, label, "passed", flush=True)
        parent = label
    root = session["retry"]["rollback"]["trial"]["hash_root"](directory / (parent + ".qcow2"), directory, payload_bytes, "B")
    require(root["bytes"] == 2**30 and root["partition_sha256"] == expected, "Signed slot B readback")
    (out / parent / "identity.json").write_text(json.dumps(root, indent=2) + "\n")
    return root


def report(attempt):
    lines = ["Signed ZunoOS 1.3.12 revision 2 — interrupted desktop save", "9 December 2026", ""]
    files = []
    for arch in release["arches"]:
        base = reports / arch
        identity = json.loads((base / f"confirm-{attempt}/identity.json").read_bytes())
        require(identity["partition_sha256"] == session["authenticated_slot_b_digest"](arch), "Candidate identity")
        lines.append(f'{arch} QEMU  PASS   Slot B SHA-256  {identity["partition_sha256"]}')
        for stage in ("cut", "recover", "confirm"):
            files.extend(p for p in (base / f"{stage}-{attempt}").iterdir() if p.is_file())
    lines.extend(["", "On each architecture Files acknowledged saving copper.txt on confirmed slot B.",
        "The harness then sent SIGKILL to its QEMU process and verified the process exit status.",
        "A new VM cold-booted a child of the interrupted disk. After ordinary login, Files",
        "reopened copper.txt and acknowledged saving birch.txt. After orderly shutdown a third",
        "boot reopened both files and verified their expected lengths and visible text.",
        "The complete final 1 GiB slot B matched the CMS-authenticated release inventory.",
        "", "copper.txt   " + first[1], "birch.txt    " + second[1],
        "", "One forced interruption per architecture. Two vCPUs and 1 GiB RAM per guest.",
        "x86-64 used BIOS/TCG and ARM64 used UEFI/HVF. The host and its storage cache stayed online.",
        "This tests loss of guest RAM after save acknowledgement. Host power failure and in-flight",
        "writes before acknowledgement are outside this result. Disposable overlays were on Seagate.",
        "", "Test harness correction: the first run sent Escape from the file preview and returned",
        "to Home before attempting the second save. The corrected run cleared the search within",
        "Files and repeated the full interruption sequence on fresh overlays. Results above use",
        "the corrected run. No signed system bytes were changed.",
        "", "Separate boot observation: the daily dpkg database backup service reported a startup",
        "failure in the x86-64 serial log; an earlier orderly-boot baseline shows the same failure.",
        "Personal file recovery passed independently. Package-database backup remains unverified.",
        "Physical ARM64 testing and overall Beta admission remain pending."])
    path = reports / "Verified-results.txt"
    path.write_text("\n".join(lines) + "\n")
    files.append(path)
    manifest = reports / "Evidence-SHA256SUMS"
    manifest.write_text("".join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(files)))
    subprocess.run(["shasum", "-a", "256", "--quiet", "-c", manifest.name], cwd=reports, check=True)
    print(len(files), "evidence files verified")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arch", choices=["amd64", "arm64", "report"])
    parser.add_argument("attempt", type=int)
    args = parser.parse_args()
    if args.arch == "report":
        report(args.attempt)
    else:
        test(args.arch, args.attempt)
