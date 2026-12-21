"""Simulate user and service state transitions against the actual TCG install branch."""
from pathlib import Path
import subprocess
import tempfile

profile = Path(__file__).resolve().parents[1]/'config/app-profiles/start-android-settings'
source = profile.read_text().split('        if [ "$silent" = 1 ]; then',1)[1].split('            touch "$runtime/app-ready"',1)[0]
source = source.replace('/run/zuno-apk-install', '"$runtime"')
with tempfile.TemporaryDirectory() as folder:
    runtime = Path(folder)
    commands = {
        'cmd': '''case "$*" in
            "activity get-started-user-state 0") echo RUNNING_UNLOCKED ;;
            "activity get-current-user") [ "$fault" = user ] && echo 10 || echo 0 ;;
            "package path --user 0 android") [ "$fault" = package ] && exit 1
                echo package:/system/framework/framework-res.apk ;;
            *) exit 1 ;;
        esac''',
        'service': '''[ "$fault" = "$2-missing" ] && exit 1
                      echo "$2: found"'''}
    for name,body in commands.items():
        path = runtime/name
        path.write_text('#!/bin/sh\n'+body+'\n')
        path.chmod(0o700)
    for fault in ('user','package','package-missing','window-missing','waydroidplatform-missing','none'):
        # The first failed probe must leave the marker absent. Restore services on retry.
        program = '''set -eu
        export runtime="$1" fault="$2" PATH="$1:$PATH"
        android() { shift; "$@"; }
        sleep() {
            test ! -e "$runtime/framework-ready" || exit 2
            test "$fault" != none || exit 3
            echo retry
            fault=none
        }
        ''' + source
        result = subprocess.run(['sh','-c',program,'probe',folder,fault],check=True,
                                timeout=4,capture_output=True,text=True)
        marker = runtime/'framework-ready'
        if not marker.is_file() or result.stdout.count('retry') != int(fault!='none'):
            raise RuntimeError((fault,result.stdout))
        marker.unlink()
        print(fault,'passed')
