"""Exercise the actual install decision logic with controlled Android command outcomes."""
from pathlib import Path
import subprocess
import tempfile
src=(Path(__file__).resolve().parents[1]/'config/app-profiles/android-app').read_text()
logic=src[src.index('verify_installed()'):src.index('    install -d -m700 "$registry"')]
prefix=r'''set -eu
task=install
package=com.farmerbb.notepad
digest=accepted
file=$PWD/sample.apk
touch "$file"
registry=$PWD/registry
mkdir "$registry"
thaw() { echo thaw; }
cmd() {
    case "$2" in
        install)
            echo requested >> requests
            case "$CASE" in
                inherited) sleep 3 2>/dev/null & echo Success ;;
                normal|busy) echo Success ;;
                empty) return 0 ;;
                *) return 124 ;;
            esac ;;
        path)
            if [ "$CASE" = missing ]; then return 1; fi
            if [ "$CASE" = busy ] && [ ! -f first ]; then touch first; return 1; fi
            if [ "$CASE" = wrongpath ]; then echo package:/system/fake; else echo package:/data/app/abc/base.apk; fi ;;
        resolve-activity)
            if [ "$CASE" = disabled ]; then echo 'No activity'; else echo com.farmerbb.notepad/.MainActivity; fi ;;
    esac
}
sha256sum() { if [ "$CASE" = wronghash ]; then echo wrong; else echo accepted; fi; }
android() {
    if [ "$1" = cmd ]; then shift; cmd "$@"; return; fi
    shift 2
    script=$1
    shift 2
    /bin/sh -ec '. ./functions; '"$script" sh "$@" 
}
'''
# Run the verification shell in a separate process so "set -e" is independent of the parent.
for case in ('normal','timeout','empty','busy','missing','wrongpath','wronghash','disabled','inherited'):
    with tempfile.TemporaryDirectory() as temp:
        wd=Path(temp)
        (wd/'functions').write_text(prefix[prefix.index('cmd()'):prefix.index('android()')])
        run=subprocess.run(['/bin/sh','-c',prefix+logic+'    echo REGISTERED\nfi\n'],cwd=wd,env={'CASE':case,'PATH':'/usr/bin:/bin'},capture_output=True,text=True,timeout=1.5 if case=='inherited' else 5)
        expected=case in ('normal','timeout','empty','busy','inherited')
        assert (wd/'requests').read_text()=='requested\n'
        assert (run.returncode==0)==expected and ('REGISTERED' in run.stdout)==expected,(case,run)
        print(case,'verified' if expected else 'refused','one install request')
