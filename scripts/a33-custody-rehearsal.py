#!/usr/bin/env python3
"""Exercise isolated ZunoOS test key custody using three networkless QEMU boots."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import textwrap
import time

MEDIA_SIZE = 1024 * 1024
MEDIA_LIMIT = MEDIA_SIZE // 2
SCRATCH_ROOT = Path("/private/tmp")
GUEST_SCRIPT = Path(__file__).with_name("a33-custody-guest.sh")

PUBLIC_FILES = {
    "token": {"recovery.crt"},
    "sign": {"ca.crt", "signing.crt", "approval.txt", "approval.cms"},
    "restore": {"recovery-proof.txt", "recovery-proof.cms"},
}

CHECKS = {
    "token": {"encrypted_recovery_token"},
    "sign": {"encrypted_signing_backup"},
    "restore": {
        "wrong_recovery_unlock_refused",
        "tampered_backup_refused",
        "exact_archive_and_both_keys_restored",
        "wrong_signing_unlock_refused",
        "wrong_recipient_refused",
        "recovered_signer_produced_signature",
    },
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def make_medium(path, data=b""):
    if len(data) > MEDIA_LIMIT:
        raise ValueError("virtual transport capacity exceeded")
    with path.open("xb") as medium:
        medium.write(bytes(MEDIA_SIZE))
        if data:
            medium.seek(0)
            medium.write(f"{len(data):012d}".encode())
            medium.seek(512)
            medium.write(data)


def read_medium(path):
    with path.open("rb") as medium:
        header = medium.read(12)
        if not re.fullmatch(rb"[0-9]{12}", header) or not 0 < int(header) <= MEDIA_LIMIT:
            raise ValueError("invalid virtual transport header")
        medium.seek(512)
        data = medium.read(int(header))
        if len(data) != int(header):
            raise ValueError("incomplete virtual transport payload")
        return data


def run_guest(args, directory, phase, media, inputs, secret_inputs, evidence):
    log = directory / f"{phase}.serial"
    command = [
        "qemu-system-aarch64", "-machine", "virt,accel=hvf", "-cpu", "host",
        "-m", "768", "-smp", "2", "-kernel", str(args.kernel), "-initrd", str(args.initrd),
        "-append", "root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3",
        "-drive", f"file={args.base},format=qcow2,if=virtio,snapshot=on",
        "-nographic", "-monitor", "none", "-nic", "none",
        "-object", "rng-random,id=rng,filename=/dev/urandom", "-device", "virtio-rng-pci,rng=rng",
    ]
    for path, readonly in media:
        command += ["-drive", f"file={path},format=raw,if=virtio,readonly={'on' if readonly else 'off'}"]

    with log.open("xb") as serial:
        guest = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=serial, stderr=serial)

        def send(line):
            guest.stdin.write(line + b"\n")
            guest.stdin.flush()

        def wait(pattern, timeout):
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                data = log.read_bytes().replace(b"\r", b"")
                if match := re.search(rb"(?m)^CUSTODY_ERROR [^\n]*", data):
                    diagnostics = [
                        line.decode(errors="replace") for line in data.splitlines()
                        if line.startswith((b"dd: ", b"mount: ", b"Error ", b"CMS Verification",
                                            b"CUSTODY_MEDIA "))
                        and all(secret not in line for secret in secret_inputs)
                    ]
                    raise RuntimeError(" / ".join([match[0].decode(), *diagnostics[-3:]]))
                if re.search(pattern, data):
                    return data
                if guest.poll() is not None:
                    raise RuntimeError(f"{phase} guest exited with status {guest.returncode}")
                time.sleep(0.15)
            raise TimeoutError(f"{phase} guest timed out waiting for {pattern!r}")

        start = time.monotonic()
        try:
            wait(rb"root@[^\n]*#", 40)
            send(b"stty -echo -echoctl && printf '\\nCUSTODY_SERIAL_READY\\n'")
            wait(rb"(?m)^CUSTODY_SERIAL_READY$", 5)
            send(b"base64 -d >/tmp/custody-guest.sh <<'CUSTODY_SCRIPT_EOF'")
            for line in textwrap.wrap(base64.b64encode(GUEST_SCRIPT.read_bytes()).decode(), 512):
                send(line.encode())
            send(b"CUSTODY_SCRIPT_EOF")
            send(f"bash /tmp/custody-guest.sh {phase}".encode())
            wait(rb"(?m)^CUSTODY_INPUT " + phase.encode() + rb"$", 10)
            for item in inputs:
                send(item)
            data = wait(rb"(?m)^CUSTODY_DONE " + phase.encode() + rb"$", 120)
        finally:
            if guest.poll() is None:
                guest.terminate()
                try:
                    guest.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    guest.kill()
                    guest.wait()
            guest.stdin.close()

    if any(secret in data for secret in secret_inputs):
        raise RuntimeError("secret echoed to guest serial")
    markers = [
        line.decode()
        for line in data.splitlines()
        if line.startswith((b"CUSTODY_GUEST ", b"CUSTODY_MEDIA ", b"CUSTODY_PASS ", b"CUSTODY_BACKUP_SHA256 ",
                            b"CUSTODY_ARCHIVE_SHA256 ", b"CUSTODY_DONE "))
    ]
    files = {}
    for match in re.finditer(rb"(?m)^CUSTODY_PUBLIC ([a-z0-9.-]+) ([A-Za-z0-9+/=]+)$", data):
        name = match[1].decode()
        if name not in PUBLIC_FILES[phase] or name in files:
            raise RuntimeError(f"{phase} guest exported an unexpected artifact")
        files[name] = base64.b64decode(match[2], validate=True)
        if b"PRIVATE KEY" in files[name]:
            raise RuntimeError(f"{phase} guest exported unexpected private material")
    passed = {line.removeprefix("CUSTODY_PASS ") for line in markers if line.startswith("CUSTODY_PASS ")}
    if files.keys() != PUBLIC_FILES[phase] or passed != CHECKS[phase]:
        raise RuntimeError(f"{phase} guest evidence is incomplete")
    (evidence / f"{phase}.log").write_text("\n".join(markers) + "\n")
    for name, content in files.items():
        (evidence / name).write_bytes(content)
    print(f"{phase}: {len(passed)} checks passed", flush=True)
    return files, markers, round(time.monotonic() - start, 2)


def verify_proof(openssl, evidence, kind):
    command = [
        openssl, "cms", "-verify", "-binary", "-inform", "DER", "-in",
        str(evidence / f"{kind}.cms"), "-purpose", "any", "-x509_strict",
        "-nointern", "-certfile", str(evidence / "signing.crt"), "-no-CAfile",
        "-no-CApath", "-no-CAstore", "-CAfile", str(evidence / "ca.crt"),
        "-out", "/dev/null", "-content",
    ]
    original = evidence / f"{kind}.txt"
    if subprocess.run(command + [str(original)], capture_output=True).returncode != 0:
        raise RuntimeError(f"{kind} signature verification failed")
    with tempfile.NamedTemporaryFile() as altered:
        altered.write(original.read_bytes() + b"altered\n")
        altered.flush()
        if subprocess.run(command + [altered.name], capture_output=True).returncode == 0:
            raise RuntimeError(f"{kind} altered challenge was accepted")


def wait_for_usb_cycle(evidence, prepared):
    event_file = evidence / "usb-cycle.json"
    deadline = time.monotonic() + 1800
    while not event_file.exists():
        if time.monotonic() >= deadline:
            raise TimeoutError("USB disconnect and reconnect were not verified before the session expired")
        time.sleep(1)
    event = json.loads(event_file.read_text())
    if (
        event["backup_sha256"] != prepared["backup_sha256"]
        or event["mountpoint"] != prepared["mountpoint"]
        or event["usb_attachment_before"] == event["usb_attachment_after"]
        or not prepared["prepared_at_unix"] <= event["usb_absent_at_unix"] < event["remounted_at_unix"]
        or not event["usb_disconnect_observed"]
        or not event["same_volume_uuid_and_usb_identity"]
    ):
        raise RuntimeError("USB cycle evidence does not match this backup")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "kernel", "initrd", "backup-dir", "evidence"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--openssl", default="/opt/homebrew/opt/openssl@3/bin/openssl")
    parser.add_argument("--physical-volume", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    for item in (args.base, args.kernel, args.initrd):
        item.resolve(strict=True)
    if args.backup_dir.parent.stat().st_dev == SCRATCH_ROOT.stat().st_dev:
        parser.error("the backup destination must be on a separate filesystem")
    if args.backup_dir.exists() or args.evidence.exists():
        parser.error("backup and evidence destinations must be new")
    if args.physical_volume is not None and (
        not args.backup_dir.resolve().is_relative_to(args.physical_volume.resolve())
        or args.physical_volume.stat().st_dev != args.backup_dir.parent.stat().st_dev
    ):
        parser.error("the backup directory must be on the selected physical volume")
    args.evidence.mkdir(mode=0o700)
    recovery_pass, ca_pass, signing_pass = [secrets.token_hex(32).encode() for _ in range(3)]

    with tempfile.TemporaryDirectory(prefix="zuno-custody-", dir=SCRATCH_ROOT) as temporary:
        work = Path(temporary)
        if args.physical_volume is not None:
            for artifact in ("base", "kernel", "initrd"):
                source = getattr(args, artifact)
                if source.stat().st_dev != work.stat().st_dev:
                    target = work / source.name
                    shutil.copyfile(source, target)
                    setattr(args, artifact, target)
        token = work / "token.raw"
        make_medium(token)
        public, _, token_seconds = run_guest(
            args, work, "token", [(token, False)], [recovery_pass], [recovery_pass], args.evidence,
        )
        recovery_certificate = base64.b64encode(public["recovery.crt"])
        transport = work / "sign-export.raw"
        make_medium(transport)
        _, signing_log, sign_seconds = run_guest(
            args, work, "sign", [(transport, False)], [ca_pass, signing_pass, recovery_certificate],
            [ca_pass, signing_pass], args.evidence,
        )
        backup_bytes = read_medium(transport)
        if f"CUSTODY_BACKUP_SHA256 {digest(backup_bytes)}" not in signing_log:
            raise RuntimeError("signing medium differs from the guest's verified backup")
        archive_digest, = [
            line.split()[1] for line in signing_log if line.startswith("CUSTODY_ARCHIVE_SHA256 ")
        ]
        backup_digest = digest(backup_bytes)
        backup_length = len(backup_bytes)
        backup = args.backup_dir / "test-signing-backup.cms"
        with tempfile.TemporaryDirectory(prefix=".custody-staging-", dir=args.backup_dir.parent) as staging:
            staged = Path(staging) / backup.name
            with staged.open("xb") as output:
                output.write(backup_bytes)
                output.flush()
                os.fsync(output.fileno())
            if digest(staged.read_bytes()) != backup_digest:
                raise RuntimeError("read-back backup differs from the original")
            args.backup_dir.mkdir(mode=0o700)
            staged.rename(backup)
        transport.unlink()
        del backup_bytes

        if args.physical_volume is not None:
            prepared = {
                "backup_sha256": backup_digest,
                "backup_path": str(backup),
                "mountpoint": str(args.physical_volume),
                "prepared_at_unix": time.time(),
            }
            (args.evidence / "backup-prepared.json").write_text(json.dumps(prepared, indent=2) + "\n")
            print("BACKUP_READY_FOR_PHYSICAL_CYCLE", flush=True)
            wait_for_usb_cycle(args.evidence, prepared)

        stored = backup.read_bytes()
        if len(stored) != backup_length or digest(stored) != backup_digest:
            raise RuntimeError("read-back backup differs from the signing guest's backup")
        restore_medium = work / "restore-import.raw"
        make_medium(restore_medium, stored)
        _, _, restore_seconds = run_guest(
            args, work, "restore", [(token, True), (restore_medium, True)],
            [recovery_pass, ca_pass, signing_pass, recovery_certificate, archive_digest.encode()],
            [recovery_pass, ca_pass, signing_pass], args.evidence,
        )
        if read_medium(restore_medium) != stored or backup.read_bytes() != stored:
            raise RuntimeError("recovery changed the backup")
        for proof in ("approval", "recovery-proof"):
            verify_proof(args.openssl, args.evidence, proof)
        report = {
            "backup_bytes": len(stored),
            "backup_sha256": digest(stored),
            "archive_sha256": archive_digest,
            "backup_path": str(args.backup_dir / backup.name),
            "backup_storage_device": args.backup_dir.stat().st_dev,
            "test_host_temp_device": work.stat().st_dev,
            "backup_source_read_back_before_restore": True,
            "backup_read_back_after_restore": True,
            "clean_arm64_qemu_guests": 3,
            "seconds_by_guest": {"token": token_seconds, "sign": sign_seconds, "restore": restore_seconds},
            "test_proofs_verified_and_tampered_proofs_refused": ["approval", "recovery-proof"],
            "physical_arm64": "pending",
            "physical_drive_disconnection_tested": args.physical_volume is not None,
            "disposable_unlocks_and_recovery_token_retained": False,
        }
        (args.evidence / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
