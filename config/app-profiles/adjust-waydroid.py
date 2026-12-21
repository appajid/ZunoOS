"""Apply the two ZunoOS adaptations to Waydroid 1.6.3 in a staging directory."""
from pathlib import Path
import sys

source, dest = map(Path, sys.argv[1:])
changes = [
    ("tools/helpers/lxc.py", "    make_entry(pulse_host_socket, pulse_container_socket[1:])",
     "    if os.path.exists(pulse_host_socket):\n        make_entry(pulse_host_socket, pulse_container_socket[1:])"),
    ("tools/actions/container_manager.py", "    # Set permissions\n    set_permissions(args)",
     "    # Software rendering uses existing device permissions on ZunoOS."),
]
for name, old, new in changes:
    text = (source / name).read_text()
    if text.count(old) != 1:
        raise ValueError(f"Review changed upstream code in {name}")
    file = dest / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text.replace(old,new))
