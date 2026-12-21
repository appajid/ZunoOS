"""Select Wine's installed Debian dependency closure and omit files supplied by the base."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys

old, base, pack, record = map(Path, sys.argv[1:])
def installed(root):
    rows = subprocess.check_output(["dpkg-query", "--admindir=" + str(root / "var/lib/dpkg"), "-W",
        "-f=" + r"${db:Status-Status}\t${Package}\t${Architecture}\t${Version}\t${Pre-Depends},${Depends}\t${Provides}\n"], text=True)
    return {name: (arch, version, deps, provides) for status, name, arch, version, deps, provides
            in (line.split("\t") for line in rows.splitlines()) if status == "installed"}

packages = installed(old)
base_packages = installed(base)
def names(expression):
    return re.findall(r"(?:^|[|,])\s*([a-z0-9][a-z0-9.+-]*)", expression)

providers = {alias: name for name, (_, _, _, provides) in packages.items() for alias in names(provides)}
pending = ["wine64", "libwine", "fonts-wine"]
if "zuno-wine-arm64-unwind-fix" in packages:
    pending.append("zuno-wine-arm64-unwind-fix")
seen = set()
copied = []
while pending:
    name = pending.pop()
    if name in seen:
        continue
    seen.add(name)
    arch, version, deps, _ = packages[name]
    if name in base_packages:
        continue
    for group in filter(str.strip, deps.split(",")):
        choice = next((key if key in packages else providers[key] for key in names(group)
                       if key in packages or key in providers), None)
        if not choice:
            raise ValueError(f"No installed provider for {name}: {group}")
        if choice in base_packages:
            for alt in group.split("|"):
                if names(alt) == [choice]:
                    constraint = re.search(r"\((<<|<=|=|>=|>>) ([^()]+)\)", alt)
                    if constraint:
                        subprocess.run(["dpkg", "--compare-versions", base_packages[choice][1],
                                        constraint[1], constraint[2]], check=True)
        pending.append(choice)
    info = old / "var/lib/dpkg/info"
    listing = info / f"{name}:{arch}.list"
    if not listing.exists():
        listing = info / f"{name}.list"
    for row in listing.read_text().splitlines():
        if not row.startswith("/usr/") or row.startswith(("/usr/share/man/", "/usr/share/locale/")):
            continue
        if row.startswith("/usr/share/doc/") and not row.endswith("/copyright"):
            continue
        path = Path(row.lstrip("/"))
        src, dst = old / path, pack / path
        if not os.path.lexists(src) or (not src.is_symlink() and src.is_dir()) or os.path.lexists(dst):
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst, follow_symlinks=False)
    copied.append([name, version])
# Debian installs this PE DLL outside Wine's search path. The generated compatibility
# link in the qualified donor is not guaranteed to appear in dpkg's package lists.
if packages["wine64"][0] == "amd64":
    src = old / "usr/x86_64-w64-mingw32/lib/zlib1.dll"
    dst = pack / "usr/lib/x86_64-linux-gnu/wine/x86_64-windows/zlib1.dll"
    if dst.is_symlink():
        dst.unlink()
    shutil.copy2(src, dst)
record.write_text(json.dumps(sorted(copied), indent=2) + "\n")
