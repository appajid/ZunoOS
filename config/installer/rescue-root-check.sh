# Sourced only by the ZunoOS rescue initramfs, before mounting its root.
# No automatic repairs and no drop to a shell on an unverified root.
zuno_rescue_stop() {
    echo "ZUNO_RESCUE_FS REFUSED reason=$1 status=$2" >&2
    echo "Rescue disk check incomplete. Use a verified copy of the rescue disk." >&2
    poweroff -f || :
    while :; do sleep 30; done
}
zuno_rescue_check() {
    local dev tool report rc pass
    dev=$1
    tool=/sbin/fsck.ext4
    report=/run/zuno-rescue-fsck.log
    [ -b "$dev" ] || zuno_rescue_stop device 1
    [ -x "$tool" ] || zuno_rescue_stop checker-unavailable 127
    echo "ZUNO_RESCUE_FS BEGIN device=$dev mode=read-only"
    rc=0
    LC_ALL=C "$tool" -fn "$dev" >"$report" 2>&1 || rc=$?
    cat "$report" || zuno_rescue_stop report 1
    [ "$rc" = 0 ] || zuno_rescue_stop checker "$rc"
    # A read-only e2fsck may report an inconsistency with exit code 0.
    # The rescue initramfs has no grep. Require the complete ordered report.
    local line step
    step=0
    while IFS= read -r line || [ -n "$line" ]; do
        case "$step:$line" in
            0:"e2fsck "[0-9]* ) step=1 ;;
            1:"Pass 1: Checking inodes, blocks, and sizes") step=2 ;;
            2:"Pass 2: Checking directory structure") step=3 ;;
            3:"Pass 3: Checking directory connectivity") step=4 ;;
            4:"Pass 4: Checking reference counts") step=5 ;;
            5:"Pass 5: Checking group summary information") step=6 ;;
            6:"C2ROOT: "[0-9]*/[0-9]*" files ("*"), "[0-9]*/[0-9]*" blocks") step=7 ;;
            *) zuno_rescue_stop warning 0 ;;
        esac
    done <"$report"
    [ "$step" = 7 ] || zuno_rescue_stop incomplete 1
    echo "ZUNO_RESCUE_FS VERIFIED device=$dev passes=5"
}
zuno_rescue_check "$ROOT"
