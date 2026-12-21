"""Read the recovered QEMU disk's GPT and hash both installed root payloads."""
import argparse
import hashlib
import json
from pathlib import Path
from android_systemui_candidate import candidate_dir
import struct
import subprocess
import tempfile
import zlib

build = (Path(__file__).resolve().parents[1] / "build").resolve()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--patched", action="store_true")
out = candidate_dir(build) if parser.parse_args().patched else build / "android-startup-after-rollback-r1/revision-2"
old = json.loads((build / "dual-note-auto-rollback-r1/verified-results.json").read_text())
records = {}


def extract(source, dest, offset, size):
    options = (f"driver=raw,offset={offset},size={size},file.driver=qcow2,"
               f"file.file.filename={str(source).replace(',', ',,')}")
    subprocess.run(["qemu-img", "convert", "--image-opts", "-O", "raw", options, dest], check=True)
    assert dest.stat().st_size == size


for arch in ("amd64", "arm64"):
    disk = (out / "embedded-trials" / arch / "failure.qcow2").resolve(strict=True)
    slots = {}
    with tempfile.TemporaryDirectory(dir=out) as folder:
        tmp = Path(folder)
        extract(disk, tmp / "gpt", 0, 34 * 512)
        data = (tmp / "gpt").read_bytes()
        assert data[512:520] == b"EFI PART"
        start, count, width, crc = struct.unpack_from("<QIII", data, 512 + 72)
        table = data[start * 512: start * 512 + count * width]
        assert len(table) == count * width and zlib.crc32(table) == crc
        for num, slot in ((3, "A"), (4, "B")):
            row = table[num * width:(num + 1) * width]
            first, last = struct.unpack_from("<QQ", row, 32)
            assert row[56:].decode("utf-16le").rstrip("\0") == f"ZUNO_ROOT_{slot}"
            payload = (out / arch / "candidate" if slot == "A" else
                       build / "notepad-ab-persistence-r1/revision-2" / arch) / "root.squashfs"
            size = payload.stat().st_size
            assert 0 < size <= (last - first + 1) * 512
            raw = tmp / slot
            extract(disk, raw, first * 512, size)
            with raw.open("rb") as actual, payload.open("rb") as expected:
                digest = hashlib.file_digest(actual, "sha256").hexdigest()
                assert digest == hashlib.file_digest(expected, "sha256").hexdigest()
            if slot == "B":
                assert digest == old["architectures"][arch]["signed_root_b_sha256"]
            slots[slot] = digest
    records[arch] = slots
(out / "recovered-slot-hashes.json").write_text(json.dumps(records, indent=2) + "\n")
print(json.dumps(records, indent=2))
