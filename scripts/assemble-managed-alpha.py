"""Verify the four offline signatures and assemble managed Alpha QA media."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ARCHES = ("amd64", "arm64")
ROLES = ("update", "rescue")
OPENSSL = "/opt/homebrew/opt/openssl@3/bin/openssl"

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--signatures", type=Path, required=True)
parser.add_argument("--candidate", choices=("rc1", "rc2", "rc2-r2", "rc2-r3", "notepad-ab", "notepad-ab-r2", "mousepad-ab", "net-ab", "gnumeric-ab", "abiword-ab", "drawing-ab", "geany-ab", "xarchiver-ab", "a4-uninstall-ab", "fresh-retention-ab", "desktop-picker-ab", "dpkg-backup-ab", "full-personal-ab", "android-registration-ab", "android-installer-ab"), default="rc1")
args = parser.parse_args()
build = Path(__file__).resolve().parents[1] / "build"
enrolled = build / "a33-managed-alpha-r1/public"
work = build / {"rc1": "a33-managed-alpha-r1", "rc2": "managed-alpha-rc2-r1",
                "rc2-r2": "managed-alpha-rc2-r2", "rc2-r3": "managed-alpha-rc2-r3",
                "android-installer-ab": "android-installer-1316-r1",
                "android-registration-ab": "android-registration-1315-r1",
                "full-personal-ab": "full-personal-1314-r1",
                "dpkg-backup-ab": "dpkg-backup-1313-r1",
                "desktop-picker-ab": "desktop-update-1312-r1/revision-2",
                "fresh-retention-ab": "fresh-retention-ab-r1",
                "a4-uninstall-ab": "a4-uninstall-ab-r1",
                "xarchiver-ab": "xarchiver-ab-r1",
                "geany-ab": "geany-ab-r1",
                "drawing-ab": "drawing-ab-r1",
                "abiword-ab": "abiword-ab-r1",
                "gnumeric-ab": "gnumeric-ab-r1",
                "net-ab": "net-ab-r1",
                "mousepad-ab": "mousepad-ab-r1",
                "notepad-ab": "notepad-ab-persistence-r1",
                "notepad-ab-r2": "notepad-ab-persistence-r1/revision-2"}[args.candidate]
update_requests = {
    "android-installer-ab": "fcec7b96b113863eb5da05b8a99dd4a7322756d853ca95c3197958485122e101",
    "android-registration-ab": "7a78e919ec48427d46c4877eccd63b901a282bb37d36410456113bca041c1bda",
    "full-personal-ab": "66fcdc3f580fa2b4338081a6ee26601a4ea8ed1aa05a102a8beb8088579e0d94",
    "dpkg-backup-ab": "7846ff6f420aed7533bd51c4e14acf6dd234d8aaf2e1e3352e3f76a2289cd7d1",
    "desktop-picker-ab": "69735b140a6ddc69f02cc86846dc3b9e5874261befa3c246c0340ec0c0f4e495",
    "fresh-retention-ab": "08f9aea322b2e01bd9e9118827a4fca8e8e237496899174034243932850b00e1",
    "a4-uninstall-ab": "8d0670505d57baab917840f6bd28193cd8d8902e2544a0668a65a1e9cbb86791",
    "xarchiver-ab": "f0dd8f013c8cc42a2ea31e532147b8473ed6968eb89495dc0cbf63eedac0ac09",
    "geany-ab": "5cba8efc3a4aa01436fc18af48531f8f0e32141cce0dad6e1d5abe6c85cb1c56",
    "drawing-ab": "da332384285d0b1ed7ffd15abbafdc60cbefa5485a2f382b9a2102dd1554d846",
    "abiword-ab": "39dbc5df355473941e38d830b06ba6961f0e588fb015a5d29b4d04225773b774",
    "gnumeric-ab": "091483bb4f608be3d3df5c748234cf8c1c46a82ccf3bfd142a6c013c2c8c93b8",
    "net-ab": "39765681f34a678337ec87c5b632ab8a85eb93fed4051ff2645b70670a04702b",
    "mousepad-ab": "9e9202ee37379cc8b5264ca1d95cbd14e26ea0854e66b85308987a8064415659",
    "notepad-ab": "4d69323f56171a41aa6bec07464537cc8b99e122b59c4ec5659d2f6b9a700333",
    "notepad-ab-r2": "0bc0027719a7bb081914de0b852cbca9dbe98e129f2f352c66638187591a6891",
}
update_only = args.candidate in update_requests
roles = ("update",) if update_only else ROLES
if update_only:
    packet = work / "Offline-Signing/signing-request.json"
    request = json.loads(packet.read_bytes())
    leaf = subprocess.check_output([OPENSSL, "x509", "-in", enrolled / "update/leaf.pem", "-outform", "DER"])
    if (hashlib.sha256(packet.read_bytes()).hexdigest() != update_requests[args.candidate] or
            hashlib.sha256(leaf).hexdigest() != request["leaf_der_sha256"]["update"]):
        parser.error("Request or enrolled update signer differs from the reviewed kit")
if {p.name for p in args.signatures.iterdir()} != {
    f"{arch}-{role}.cms" for arch in ARCHES for role in roles
}:
    parser.error("Expected the exact CMS signature files for this request")
proofs = {}
for arch in ARCHES:
    for role in roles:
        source = args.signatures / f"{arch}-{role}.cms"
        if source.is_symlink() or not source.is_file() or not 0 < source.stat().st_size <= 65536:
            parser.error(f"Invalid signature file {source.name}")
        proof = source.read_bytes()
        trusted = enrolled / role
        doc = work / arch / ("update-manifest.raucm" if role == "update" else "rescue-template-pin.txt")
        subprocess.run([
            OPENSSL, "verify", "-x509_strict", "-check_ss_sig", "-crl_check",
            "-trusted", str(trusted / "ca.pem"), "-CRLfile", str(trusted / "crl.pem"),
            str(trusted / "leaf.pem"),
        ], check=True)
        # Require the exact enrolled leaf and the exact reviewed signing input.
        command = [
            OPENSSL, "cms", "-verify", "-binary", "-inform", "DER",
            "-purpose", "any", "-x509_strict", "-nointern", "-no-CApath", "-no-CAstore",
            "-CAfile", str(trusted / "ca.pem"), "-certfile", str(trusted / "leaf.pem"),
        ]
        if role == "rescue":
            command.extend(("-content", str(doc)))
        decoded = subprocess.run(command, input=proof, capture_output=True, check=True).stdout
        if update_only and hashlib.sha256(decoded).hexdigest() != request["inputs"][f"{arch}-update-manifest.raucm"]:
            raise RuntimeError(f"{source.name} does not authenticate the reviewed offline signing input")
        if decoded != doc.read_bytes():
            raise RuntimeError(f"{source.name} authenticates different bytes")
        proofs[arch, role] = proof
def write_bundle(construction, target, cms):
    # The scratch file is private and on the same volume. Clone the large
    # payload on macOS, then replace just the variable-length CMS trailer.
    if target.exists():
        raise FileExistsError(target)
    if sys.platform == "darwin" and args.candidate not in ("geany-ab", "xarchiver-ab", "a4-uninstall-ab", "fresh-retention-ab", "desktop-picker-ab", "dpkg-backup-ab", "full-personal-ab", "android-registration-ab", "android-installer-ab"):
        subprocess.run(["cp", "-c", str(construction), str(target)], check=True)
    else:
        shutil.copyfile(construction, target)
    with target.open("r+b") as output:
        output.seek(-8, os.SEEK_END)
        trailer_length = int.from_bytes(output.read(8), "big")
        payload_length = output.tell() - 8 - trailer_length
        if not (0 < trailer_length <= 65536 and payload_length > 0 and payload_length % 4096 == 0):
            raise ValueError("Invalid construction bundle trailer")
        output.seek(payload_length)
        output.write(cms)
        output.write(len(cms).to_bytes(8, "big"))
        output.truncate()
        output.flush()
        os.fsync(output.fileno())


# Stage large Geany bundles on the same volume as their final media.
media_volume = (work / "artifacts").resolve(strict=True) if args.candidate in ("geany-ab", "xarchiver-ab", "a4-uninstall-ab", "fresh-retention-ab", "desktop-picker-ab", "dpkg-backup-ab", "full-personal-ab", "android-registration-ab", "android-installer-ab") else work
with tempfile.TemporaryDirectory(prefix=".alpha-assembly-", dir=media_volume) as name, tempfile.TemporaryDirectory(dir=work) as records:
    scratch = Path(name)
    publication = {}
    for arch in ARCHES:
        base = work / arch
        bundle = scratch / f"{arch}.raucb"
        if update_only:
            target = base / "media/managed-alpha.raucb"
            target.parent.mkdir(exist_ok=True)
            if target.exists():
                raise FileExistsError(target)
            write_bundle(base / "construction.raucb", bundle, proofs[arch, "update"])
            publication[bundle] = target
            continue
        rescue = scratch / f"{arch}-rescue.img"
        signature = scratch / f"{arch}-rescue.cms"
        publication.update({
            bundle: base / "fixtures/managed-alpha.raucb",
            rescue: base / "managed-rescue.img",
            signature: base / "rescue-template-pin.cms",
        })
        if any(path.exists() for path in publication.values()):
            raise FileExistsError("Managed Alpha assembly already exists")
        (base / "fixtures").mkdir(exist_ok=True)
        write_bundle(base / "construction.raucb", bundle, proofs[arch, "update"])
        signature.write_bytes(proofs[arch, "rescue"])
        subprocess.run(
            ["cp", "-c", str(base / "managed-rescue-signing-pending.img"), str(rescue)], check=True,
        )
    if args.candidate in ("mousepad-ab", "net-ab", "gnumeric-ab", "abiword-ab", "drawing-ab", "geany-ab", "xarchiver-ab", "a4-uninstall-ab", "fresh-retention-ab", "desktop-picker-ab", "dpkg-backup-ab", "full-personal-ab", "android-registration-ab", "android-installer-ab"):
        report = {"request_sha256":update_requests[args.candidate], "architectures":{}}
        for arch in ARCHES:
            bundle = scratch / f"{arch}.raucb"
            with bundle.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            report["architectures"][arch] = dict(
                cms_sha256=hashlib.sha256(proofs[arch, "update"]).hexdigest(),
                manifest_sha256=request["inputs"][f"{arch}-update-manifest.raucm"],
                bundle_sha256=digest, bundle_bytes=bundle.stat().st_size)
        record=Path(records)/"signed-bundle-verification.json"
        record.write_text(json.dumps(report,indent=2)+"\n")
        if (work/record.name).exists(): raise FileExistsError(work/record.name)
        publication[record]=work/record.name
    for source, target in publication.items():
        source.rename(target)
    print("Verified signatures and assembled the requested Managed Alpha media.")
