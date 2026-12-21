"""Check the pinned System UI engineering APK against its incremental rebuild."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

SIGNATURE = re.compile(r"META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))", re.I)
STOCK = "cfd004cabd71e43930b584faf2f754cbbee9c1febe5ea3e0a142e3400537ea26"


def content(path):
    with zipfile.ZipFile(path) as apk:
        entries = {n: hashlib.sha256(apk.read(n)).hexdigest()
                   for n in apk.namelist() if not SIGNATURE.fullmatch(n)}
        if len(apk.namelist()) != len(set(apk.namelist())):
            raise ValueError("Duplicate APK entry")
        return entries


def audit(stock, candidate, launcher=False):
    expected = "1b1c916340d56b793b345cffba271a5e24869013ed31aa5c8818e7bc30136a38" if launcher else STOCK
    added = "classes8.dex" if launcher else "classes3.dex"
    assert hashlib.sha256(stock.read_bytes()).hexdigest() == expected
    left, right = content(stock), content(candidate)
    assert right.keys() - left.keys() == {added} and not left.keys() - right.keys()
    changed = [name for name in left if left[name] != right[name]]
    assert len(changed) == 1 and re.fullmatch(r"classes[0-9]*\.dex", changed[0])
    return dict(stock_sha256=expected, patched_sha256=hashlib.sha256(candidate.read_bytes()).hexdigest(),
                changed=changed, added=[added], unchanged_entries=len(left)-1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--launcher", action="store_true")
    args = parser.parse_args()
    print(json.dumps(audit(args.stock, args.candidate, args.launcher), indent=2))
