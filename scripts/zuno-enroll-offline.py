#!/usr/bin/env python3
"""Generate ZunoOS enrollment keys and export only public enrollment proofs."""

import argparse
from getpass import getpass
from hashlib import sha256
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess

ROLES = ("update", "rescue", "bootstrap")
PUBLIC = ("ca.pem", "leaf.pem", "crl.pem")
REQUEST = (
    rb"ZUNOOS_ENROLLMENT_V1\nchannel=(managed-alpha|qualification)\n"
    rb"architectures=amd64,arm64\nnonce=[0-9a-f]{64}\n"
)
CA_CONFIG = """[ca]
default_ca = issuer
[issuer]
dir = .
database = $dir/index
new_certs_dir = $dir/issued
certificate = $dir/ca.pem
private_key = $dir/ca.key.pem
serial = $dir/serial
crlnumber = $dir/crlnumber
default_days = 90
default_crl_days = 30
default_md = sha256
policy = subject
[subject]
commonName = supplied
[signer]
basicConstraints = critical,CA:false
keyUsage = critical,digitalSignature
extendedKeyUsage = critical,codeSigning
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
"""


def ssl(openssl, directory, *args, unlock=None):
    result = subprocess.run(
        [openssl, *args], cwd=directory,
        input=(unlock + "\n").encode() if unlock is not None else b"",
        capture_output=True,
    )
    if result.returncode:
        raise RuntimeError(f"OpenSSL {args[0]} failed: "
                           + result.stderr.decode(errors="replace").strip())
    return result.stdout


def collect_unlocks(test):
    if test:
        return {(role, kind): secrets.token_hex(32) for role in ROLES for kind in ("ca", "leaf")}
    # Require a controlling terminal. getpass must never fall back to piped input.
    with open("/dev/tty", "r"):
        pass
    accepted = {}
    print("Choose six different passphrases of at least 16 characters each.")
    for role in ROLES:
        for kind in ("ca", "leaf"):
            label = f"{role} {kind}"
            while True:
                entered = getpass(f"New passphrase for {label}: ")
                if len(entered) < 16:
                    print("Too short. Enter at least 16 characters.")
                    continue
                if entered in accepted.values():
                    print("That passphrase was already used. Choose a different one.")
                    continue
                if entered != getpass(f"Confirm passphrase for {label}: "):
                    print("The confirmation did not match. Try this key again.")
                    continue
                accepted[role, kind] = entered
                break
    return accepted


def create_role(openssl, src, dest, role, channel, unlocks):
    src.mkdir()
    dest.mkdir()
    (src / "issued").mkdir()
    (src / "index").touch()
    (src / "serial").write_text("1000\n")
    (src / "crlnumber").write_text("1000\n")
    (src / "ca.cnf").write_text(CA_CONFIG)
    for kind in ("ca", "leaf"):
        key = f"{kind}.key.pem"
        ssl(openssl, src, "genpkey", "-algorithm", "RSA", "-pkeyopt",
            "rsa_keygen_bits:4096", "-aes-256-cbc", "-pass", "stdin", "-out", key,
            unlock=unlocks[role, kind])
        with (src / key).open("rb") as handle:
            if handle.readline().rstrip() != b"-----BEGIN ENCRYPTED PRIVATE KEY-----":
                raise RuntimeError("expected an encrypted PKCS#8 key")
    ssl(openssl, src, "req", "-new", "-x509", "-sha256", "-days", "1825", "-key", "ca.key.pem",
        "-passin", "stdin", "-subj", f"/CN=ZunoOS {channel} {role} CA",
        "-addext", "basicConstraints=critical,CA:true,pathlen:0",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign", "-addext", "subjectKeyIdentifier=hash",
        "-addext", "authorityKeyIdentifier=keyid:always", "-out", "ca.pem", unlock=unlocks[role, "ca"])
    ssl(openssl, src, "req", "-new", "-sha256", "-key", "leaf.key.pem", "-passin", "stdin",
        "-subj", f"/CN=ZunoOS {channel} {role} signer", "-out", "leaf.csr", unlock=unlocks[role, "leaf"])
    ssl(openssl, src, "ca", "-batch", "-notext", "-config", "ca.cnf", "-passin", "stdin",
        "-extensions", "signer", "-in", "leaf.csr", "-out", "leaf.pem", unlock=unlocks[role, "ca"])
    ssl(openssl, src, "ca", "-config", "ca.cnf", "-passin", "stdin", "-gencrl",
        "-out", "crl.pem", unlock=unlocks[role, "ca"])
    for name in PUBLIC:
        shutil.copyfile(src / name, dest / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New directory on your offline storage")
    parser.add_argument("--openssl", default="openssl")
    parser.add_argument("--qualification", action="store_true", help="Disposable test PKI only")
    args = parser.parse_args()
    os.umask(0o077)
    openssl = shutil.which(args.openssl)
    if openssl is None or not ssl(openssl, None, "version").startswith(b"OpenSSL 3."):
        parser.error("OpenSSL 3.x is required")
    with args.request.open("rb") as handle:
        request = handle.read(1024)
    matched = re.fullmatch(REQUEST, request)
    if matched is None:
        parser.error("invalid enrollment request")
    channel = matched[1].decode()
    if args.qualification != (channel == "qualification"):
        parser.error("request channel does not match the selected mode")
    out = args.output.resolve()
    if out.exists():
        parser.error("the output directory must be new")
    if not args.qualification:
        print(request.decode(), end="")
        if input("With the signing machine offline, type ENROLL to continue: ") != "ENROLL":
            parser.error("enrollment not confirmed")
    unlocks = collect_unlocks(args.qualification)
    out.mkdir()
    private = out / "private"
    public = out / "public-enrollment"
    private.mkdir()
    public.mkdir()
    for role in ROLES:
        create_role(openssl, private / role, public / role, role, channel, unlocks)
    entries = [
        f"{sha256((public / role / name).read_bytes()).hexdigest()}  {role}/{name}\n"
        for role in ROLES for name in PUBLIC
    ]
    manifest = public / "enrollment.txt"
    manifest.write_bytes(request + "".join(entries).encode())
    for role in ROLES:
        ssl(openssl, private / role, "cms", "-sign", "-binary", "-nocerts", "-md", "sha256",
            "-in", str(manifest), "-signer", "leaf.pem", "-inkey", "leaf.key.pem", "-passin", "stdin",
            "-outform", "DER", "-out", str(public / role / "proof.cms"), unlock=unlocks[role, "leaf"])
    print(f"Enrollment manifest SHA-256: {sha256(manifest.read_bytes()).hexdigest()}")
    print(f"Public export: {public}")
    print("Keep the private directory on your offline storage.")


if __name__ == "__main__":
    main()
