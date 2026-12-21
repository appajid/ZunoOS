#!/bin/sh
set -eu
exec 3<>/dev/virtio-ports/org.zunoos.abqa
mount -t 9p -o trans=virtio,version=9p2000.L,ro caproof /state/inbox
slot=$(sed -n 's/.*rauc.slot=\([^ ]*\).*/\1/p' /proc/cmdline)
phase=$(cat /usr/lib/zunoos/trust/update/phase)
update=/usr/lib/zunoos/zuno-update
echo "CA_QA_READY slot=$slot phase=$phase"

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
}

preflight() {
    install -m0600 "/state/inbox/$1.raucb" /state/rauc/local-candidate.raucb
    set +e
    /usr/lib/zunoos/zuno-trust verify-staged
    result=$?
    set -e
    rm -f /state/rauc/local-candidate.raucb
    test "$result" = "$2"
}

while IFS= read -r command <&3; do
    case "$command:$phase" in
        REJECT:old) stage old-test 1 ;;
        CHECK:new)
            stage old-test 1
            preflight new-test 0
            ;;
        ROTATE:old) stage bridge-old 0 ;;
        ROTATE:new) stage bridge-new 0 ;;
        STOP:new) sync; systemctl poweroff ;;
        *) exit 64 ;;
    esac
    test "$(cat /var/lib/zuno-user/c2-persistence.txt)" = 'A3.2 saved note!'
    echo "CA_QA_DONE slot=$slot phase=$phase command=$command"
    if [ "$command" = ROTATE ]; then sync; systemctl reboot; fi
done
