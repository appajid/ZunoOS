#!/bin/sh
set -eu
exec 3<>/dev/virtio-ports/org.zunoos.abqa
mount -t 9p -o trans=virtio,version=9p2000.L,ro a33bundles /state/inbox
slot=$(sed -n 's/.*rauc.slot=\([^ ]*\).*/\1/p' /proc/cmdline)
phase=$(cat /usr/lib/zunoos/trust/update/phase)
echo "A33_READY slot=$slot phase=$phase"
update=/usr/lib/zunoos/zuno-update
trust=/usr/lib/zunoos/zuno-trust

verify() {
    install -m0600 "/state/inbox/$1.raucb" /state/rauc/local-candidate.raucb
    set +e
    "$trust" verify-staged
    result=$?
    set -e
    rm /state/rauc/local-candidate.raucb
    test "$result" = "$2"
    echo "A33_PREFLIGHT slot=$slot phase=$phase signer=$1 exit=$result"
}

stage() {
    set +e
    "$update" stage "$1.raucb"
    result=$?
    while [ "$result" = 75 ]; do
        sleep 1
        "$update" stage-status
        result=$?
    done
    set -e
    test "$result" = "$2"
    echo "A33_WORKER slot=$slot phase=$phase signer=$1 exit=$result"
}

while IFS= read -r command <&3; do
    case "$command:$phase" in
        CHECK:overlap) verify old 0; verify new 0; verify rescue-role 2 ;;
        CHECK:retired) verify old 2; verify new 0; stage old 1 ;;
        ROTATE:overlap|ROTATE:retired) stage rotation 0; sync; systemctl reboot ;;
        STOP:retired) sync; systemctl poweroff ;;
        *) exit 64 ;;
    esac
    if [ "$command" = CHECK ]; then
        test "$(cat /var/lib/zuno-user/c2-persistence.txt)" = 'A3.2 saved note!'
        echo "A33_CHECK_DONE slot=$slot phase=$phase"
    fi
done
