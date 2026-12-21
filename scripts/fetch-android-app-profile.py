"""Fetch the vanilla Waydroid images for the ZunoOS engineering profile."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
from zipfile import ZipFile

def fetch(arch, part, output):
    remote_arch = {"amd64": "x86_64", "arm64": "arm64_only"}[arch]
    channel = "system/lineage" if part == "system" else "vendor"
    flavor = "VANILLA" if part == "system" else "MAINLINE"
    url = f"https://ota.waydro.id/{channel}/waydroid_{remote_arch}/{flavor}.json"
    dest = output / arch
    dest.mkdir(parents=True, exist_ok=True)
    record = dest / f"{part}-source.json"
    if record.exists():
        meta = json.loads(record.read_text())
    else:
        data = subprocess.check_output(["curl", "-fsSL", "--retry", "2", url])
        meta = json.loads(data)["response"][0]
        if meta["romtype"] != flavor or not meta["url"].startswith("https://sourceforge.net/projects/waydroid/files/"):
            raise ValueError("Unexpected OTA channel")
        record.write_text(json.dumps(meta, indent=2) + "\n")
    archive = dest / f"{part}.zip"
    partial = archive.with_suffix(".part")
    if not archive.exists():
        subprocess.run(["curl", "-fsSL", "--retry", "3", "-C", "-", "-o", str(partial), meta["url"]], check=True)
    path = archive if archive.exists() else partial
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    if path.stat().st_size != meta["size"] or digest != meta["id"]:
        raise ValueError(f"{arch}/{part} image differs from OTA metadata")
    if path == partial:
        partial.rename(archive)
    raw = dest / f"{part}.img"
    if not raw.exists():
        with ZipFile(archive) as zipped, zipped.open(raw.name) as src, raw.with_suffix(".img.part").open("wb") as dst:
            shutil.copyfileobj(src, dst, 1024**2)
        raw.with_suffix(".img.part").rename(raw)
    print(arch, part, digest, archive.stat().st_size, flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--arch",action="append",choices=("arm64","amd64"))
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(fetch, arch, part, args.output) for arch in (args.arch or ("amd64", "arm64")) for part in ("vendor", "system")]
        for job in jobs:
            job.result()
