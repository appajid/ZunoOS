#!/usr/bin/env python3
"""Verify the ZunoOS public enrollment package on amd64 and arm64 QEMU stages."""

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

ARCHITECTURES = ("amd64", "arm64")
ROLES = ("update", "rescue", "bootstrap")

CHECK = Path(__file__).with_name("a33-enroll-check.sh")

SUITE = r"""
set -euo pipefail
cd /run/zuno-enrollment
test "$(awk 'NR > 2 { sub(/:$/, "", $1); print $1 }' /proc/net/dev)" = lo
! grep -Eq ' - (9p|virtiofs) ' /proc/self/mountinfo
test "$(uname -m)" = "$1"
echo "ENROLLMENT_RUNTIME $(uname -m) $(openssl version) loopback-only no-host-shares"
expected=$2
channel=$3
nonce=$4
verify() { bash check.sh public "$1" "$2" "$3"; }
refuse() {
    local label=$1
    shift
    if verify "$@" >/run/zuno-enrollment/refused.log 2>&1; then
        echo "ENROLLMENT_UNEXPECTED_ACCEPT $label"
        exit 1
    fi
    echo "ENROLLMENT_REFUSED $label"
}
verify "$expected" "$channel" "$nonce"
refuse wrong_pin "$(printf '%064d' 0)" "$channel" "$nonce"
refuse wrong_nonce "$expected" "$channel" "$(printf '%064d' 0)"
other_channel=qualification
if [ "$channel" = qualification ]; then other_channel=managed-alpha; fi
refuse wrong_channel "$expected" "$other_channel" "$nonce"
mv public/bootstrap/proof.cms bootstrap.cms
cp public/update/proof.cms public/bootstrap/proof.cms
refuse update_as_bootstrap "$expected" "$channel" "$nonce"
mv bootstrap.cms public/bootstrap/proof.cms
mv public/rescue/crl.pem rescue.crl
refuse missing_rescue_crl "$expected" "$channel" "$nonce"
mv rescue.crl public/rescue/crl.pem
cp public/enrollment.txt enrollment.original
printf '\n' >> public/enrollment.txt
refuse modified_manifest "$expected" "$channel" "$nonce"
mv enrollment.original public/enrollment.txt
echo ENROLLMENT_SUITE_COMPLETE
"""


def read_public(directory, openssl):
    want = {"enrollment.txt", *ROLES}
    if directory.is_symlink() or {p.name for p in directory.iterdir()} != want:
        raise ValueError("select only the public-enrollment export directory")
    for role in ROLES:
        path = directory / role
        if path.is_symlink() or {p.name for p in path.iterdir()} != {
            "ca.pem", "leaf.pem", "crl.pem", "proof.cms",
        }:
            raise ValueError(f"unexpected files in the {role} export")
    data = {}
    for relative in ["enrollment.txt", *(f"{role}/{name}" for role in ROLES
                      for name in ("ca.pem", "leaf.pem", "crl.pem", "proof.cms"))]:
        path = directory / relative
        if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 16384:
            raise ValueError(f"invalid input file {relative}")
        data[relative] = path.read_bytes()
        if path.suffix == ".pem":
            label = b"X509 CRL" if path.name == "crl.pem" else b"CERTIFICATE"
            if not re.fullmatch(
                rb"-----BEGIN " + label + rb"-----\n[A-Za-z0-9+/=\n]+-----END "
                + label + rb"-----\n", data[relative],
            ):
                raise ValueError(f"expected exactly one public PEM object in {relative}")
        if path.suffix == ".cms":
            decoded = subprocess.run(
                [openssl, "cms", "-cmsout", "-inform", "DER", "-print"],
                input=data[relative], capture_output=True,
            )
            if decoded.returncode or b"contentType: pkcs7-signedData" not in decoded.stdout or not all(
                marker in decoded.stdout for marker in (
                    b"eContent: <ABSENT>", b"certificates:\n      <ABSENT>",
                    b"crls:\n      <ABSENT>",
                )
            ):
                raise ValueError(f"expected a detached public signature in {relative}")
    return data


def run(arch, stage, files, expected, channel, nonce, evidence):
    arm = arch == "arm64"
    machine = "aarch64" if arm else "x86_64"
    log = evidence / f"{arch}.serial.log"
    command = [
        f"qemu-system-{machine}", "-machine", "virt" if arm else "q35",
        "-accel", "hvf" if arm else "tcg", "-cpu", "host" if arm else "max",
        "-m", "768", "-smp", "2",
        "-kernel", str(stage / "vmlinuz"), "-initrd", str(stage / "initrd.img"),
        "-append", f'root=/dev/vda{"" if arm else "1"} rw rootfstype=ext4 '
                   f'console={"ttyAMA0" if arm else "ttyS0"} init=/bin/bash loglevel=3',
        "-drive", f"file={stage}/retry-stage.img,format=raw,if=virtio,snapshot=on",
        "-nographic", "-monitor", "none", "-nic", "none",
    ]
    with log.open("xb") as serial:
        guest = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=serial, stderr=serial)

        def wait(marker, seconds):
            until = time.monotonic() + seconds
            while time.monotonic() < until:
                output = log.read_bytes().replace(b"\r", b"")
                if re.search(marker, output):
                    return output
                if guest.poll() is not None:
                    raise RuntimeError(f"{arch} exited early, see {log}")
                time.sleep(0.15)
            raise TimeoutError(f"{arch} did not reach {marker!r}, see {log}")

        def send(line):
            guest.stdin.write(line + b"\n")
            guest.stdin.flush()

        def write_guest_file(filename, contents):
            send(f"base64 -d >/run/zuno-enrollment/{filename} <<'END_PUBLIC_FILE'".encode())
            encoded = base64.b64encode(contents)
            for offset in range(0, len(encoded), 512):
                send(encoded[offset:offset + 512])
            send(b"END_PUBLIC_FILE")

        try:
            wait(rb"root@[^\n]*#", 90)
            send(b"stty -echo && mkdir -p /run/zuno-enrollment/public/{update,rescue,bootstrap}"
                 b" && printf '\\nENROLLMENT_SERIAL_READY\\n'")
            wait(rb"(?m)^ENROLLMENT_SERIAL_READY$", 8)
            write_guest_file("check.sh", CHECK.read_bytes())
            write_guest_file("suite.sh", SUITE.encode())
            for filename, content in files.items():
                write_guest_file(f"public/{filename}", content)
            send(f"bash /run/zuno-enrollment/suite.sh {machine} {expected} {channel} {nonce}".encode())
            transcript = wait(rb"(?m)^(?:ENROLLMENT_SUITE_COMPLETE|ENROLLMENT_UNEXPECTED_ACCEPT [a-z_]+)$", 40)
        finally:
            if guest.poll() is None:
                guest.terminate()
                try:
                    guest.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    guest.kill()
                    guest.wait()
            guest.stdin.close()
    refused = {m.decode() for m in re.findall(rb"(?m)^ENROLLMENT_REFUSED ([a-z_]+)$", transcript)}
    if refused != {"wrong_pin", "wrong_nonce", "wrong_channel", "update_as_bootstrap",
                   "missing_rescue_crl", "modified_manifest"} or not re.search(
        rb"(?m)^ENROLLMENT_VERIFIED " + channel.encode() + b" " + expected.encode() + rb"$", transcript
    ) or b"ENROLLMENT_SUITE_COMPLETE" not in transcript:
        raise RuntimeError(f"{arch} did not pass the enrollment suite, see {log}")
    return {"architecture": arch, "verified": True, "refused": sorted(refused),
            "serial_log": log.name, "serial_sha256": hashlib.sha256(log.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("public", "request", "build", "evidence"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--expected-digest", required=True)
    parser.add_argument("--openssl", default="openssl")
    args = parser.parse_args()
    request = args.request.read_bytes()
    parsed = re.fullmatch(
        rb"ZUNOOS_ENROLLMENT_V1\nchannel=(managed-alpha|qualification)\n"
        rb"architectures=amd64,arm64\nnonce=([0-9a-f]{64})\n", request,
    )
    if parsed is None or not re.fullmatch("[0-9a-f]{64}", args.expected_digest):
        parser.error("a valid enrollment request and independently supplied SHA-256 digest are required")
    channel, nonce = (part.decode() for part in parsed.groups())
    files = read_public(args.public, args.openssl)
    if hashlib.sha256(files["enrollment.txt"]).hexdigest() != args.expected_digest:
        parser.error("the supplied manifest does not match the independently supplied SHA-256")
    args.evidence.mkdir(mode=0o700)
    with ThreadPoolExecutor(max_workers=2) as workers:
        completed = workers.map(
            lambda arch: run(
                arch, (args.build / f"a32cleanup-r1-{arch}").resolve(), files,
                args.expected_digest, channel, nonce, args.evidence,
            ),
            ARCHITECTURES,
        )
        results = list(completed)
    report = {"channel": channel, "manifest_sha256": args.expected_digest,
              "request_sha256": hashlib.sha256(request).hexdigest(), "targets": results,
              "physical_arm64": "pending"}
    (args.evidence / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
