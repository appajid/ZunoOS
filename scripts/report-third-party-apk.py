"""Validate both QEMU receipts and write the third-party Android compatibility result."""
import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree
from apk_note_lifecycle import HASH, PACKAGE

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    parser.add_argument("--arm64",default="arm64-verified")
    parser.add_argument("--amd64",default="amd64-verified")
    args=parser.parse_args()
    root=args.results.resolve()
    apk=root/"media/Notepad-3.0.6.apk"
    assert digest(apk)==HASH
    lines=["ZunoOS third-party Android APK verification","",
           "Tested Braden Farmer's Notepad 3.0.6 on the unsigned ZunoOS r11 desktop engineering images.",
           "Downloaded the same APK for both guests from https://github.com/farmerbb/Notepad/releases/tag/122.",
           f"APK size {apk.stat().st_size:,} bytes. SHA-256 {HASH}.",
           "Each guest started its offline Android runtime through the ZunoOS Apps page. The test supplied the APK",
           "on read-only QA media and used the Android package manager to install and uninstall it.",
           "The test delivered a unique note via Android's Share intent and pressed Save in the editor.",
           "It force-stopped the process, launched the ordinary Notepad main activity without note text,",
           "selected the stored note and checked its complete text in the reader. After uninstall, it",
           "checked the package list, process list and app-private data directory. The VM then shut down.",""]
    for arch in ("amd64","arm64"):
        folder=root/getattr(args,arch)
        candidate=root.parent/"r11"/arch
        qa=json.loads((folder/"app-checks.json").read_text())
        run=json.loads((folder/"runtime.json").read_text())
        baseline=json.loads((candidate/"android-qa/runtime.json").read_text())
        pin=dict(reversed(line.split()) for line in (candidate/"candidate.sha256").read_text().splitlines())
        assert qa["package"]==PACKAGE and qa["version"]=="3.0.6" and qa["apk_sha256"]==HASH
        assert qa["guest"]==run["architecture"]==arch
        assert all(qa[k] is True for k in ("installed_apk_digest_matched","note_verified_in_reopened_app","uninstalled","private_data_removed"))
        assert qa["editor_pid"].isdigit() and qa["reopened_pid"].isdigit() and qa["editor_pid"]!=qa["reopened_pid"]
        assert PACKAGE+"/.activity.NoteEditActivity" in qa["editor_activity"]
        assert PACKAGE+"/.MainActivity" in qa["reopened_activity"]
        assert run["serial_sha256"]==digest(folder/"desktop.serial.log")
        assert run["rescued_input_sha256"]==baseline["rescued_input_sha256"]==digest(candidate/"qa-boot.qcow2")
        assert digest(candidate/"android.squashfs")==pin["android.squashfs"]
        assert digest(candidate/"root.squashfs")==pin["root.squashfs"]
        note=(folder/"note.txt").read_text().strip()
        assert note==qa["note"] and note.startswith("Zuno-"+arch+"-")
        evidence={}
        for label in ("editor","reopened-list","reopened-note"):
            path=folder/(label+".xml")
            nodes=list(ElementTree.parse(path).iter("node"))
            assert any(n.get("package")==PACKAGE and n.get("text")==note for n in nodes)
            if label=="reopened-note":
                assert {n.get("content-desc") for n in nodes} & {"Edit","Save"}
            evidence[path.name]=digest(path)
        for label in ("notepad-editor","notepad-reopened"):
            path=folder/(label+".png")
            evidence[path.name]=digest(path)
            assert evidence[path.name]==run["screenshots"][label]["png_sha256"]
        evidence["desktop.serial.log"]=run["serial_sha256"]
        for name in ("app-checks.json","runtime.json","note.txt"):
            evidence[name]=digest(folder/name)
        (folder/"evidence.sha256").write_text("".join(f"{sha}  {name}\n" for name,sha in evidence.items()))
        lines.extend([f"{arch}: PASS on {run['guest_vcpus']} vCPUs and {run['guest_memory_mib']} MiB RAM.",
            f"  Saved and reopened note: {note}. Editor PID {qa['editor_pid']}, relaunched PID {qa['reopened_pid']}.",
            f"  Removed package {PACKAGE} and verified /data/user/0/{PACKAGE} absent.",
            f"  ZunoOS root SHA-256 {pin['root.squashfs']}.",f"  Android pack SHA-256 {pin['android.squashfs']}.",
            f"  Relative evidence directory: {folder.name}/ (screenshots, Android UI trees, QEMU transcript, hashes).",""])
    failed=root/"amd64-three-gib-cold"/"desktop.serial.log"
    if failed.is_file() and b"ZAPK0010E=137!" in failed.read_bytes():
        lines+=["Earlier x86-64 cold run with 3 GiB: Android installed the APK and launched its editor.",
                "The separate UI inspection process then exited with status 137. That run did not qualify.",
                "The passing run's allocation is a test configuration. Minimum app RAM was not measured.",""]
    if (root/"amd64-system-ui-dialog/editor-failed.xml").is_file():
        lines+=["An earlier 4 GiB x86 cold run displayed Android's System UI unresponsive dialog over the editor.",
                "The controller recognizes that specific system dialog, selects Wait, and requires the real app",
                "to respond afterward. A cold-start System UI stall remains a limitation of the emulated profile.",""]
    lines += ["The test adds no software to the ZunoOS system image. It qualifies this APK on the Android 13",
              "engineering runtime. General desktop APK installation, persistence across an OS reboot or update,",
              "signed release qualification and physical ARM64 testing remain separate checks.",
              "The test harness supplies Android's Java class path and storage environment to its UI inspector,",
           "dismisses the app's first-use dialogs and compresses UI dumps for transfer over the emulated UART.",
           "Reproduce from the ZunoOS source tree with scripts/test-third-party-apk.py ARCH NEW_RESULT_DIR",
           "where ARCH is amd64 or arm64 and the new directory is alongside media/. Verify the pair using",
           "scripts/report-third-party-apk.py RESULT_ROOT --amd64 AMD64_DIRNAME --arm64 ARM64_DIRNAME."]
    (root/"Verification.txt").write_text("\n".join(lines)+"\n")

if __name__=="__main__":
    main()
