#!/bin/sh
# Invoked by the debug console of a disposable encrypted QA installation.
set -eu
probe=/run/rc2-qa/probe
owner() {
    unit=$(systemctl list-units --state=running --plain --no-legend 'zuno-login@*.service' | awk '{print $1}')
    test -n "$unit"
    systemctl show --value --property=MainPID "$unit"
}

case "$1" in
    prelogin)
        test ! -e /run/zuno-login/active
        if /usr/lib/zunoos/zuno-session-resources admit; then exit 1; fi
        test "$(systemctl show --value --property=MainPID zuno-app.service)" = 0
        test "$(systemctl show --value --property=MainPID zuno-portal.service)" = 0
        ;;
    sleep-capabilities)
        if test -r /sys/power/state; then
            printf 'ZUNO_RC2_POWER_STATE %s\n' "$(cat /sys/power/state)"
        fi
        if test -r /sys/power/mem_sleep; then
            printf 'ZUNO_RC2_MEM_SLEEP %s\n' "$(cat /sys/power/mem_sleep)"
        fi
        ;;
    arm-rtc-arm)
        rtc=/sys/class/rtc/rtc0
        if test -w "$rtc/wakealarm" &&
           test -w "$rtc/device/power/wakeup" &&
           printf 'enabled\n' > "$rtc/device/power/wakeup" &&
           dmesg -n 7 &&
           printf '0\n' > "$rtc/wakealarm" &&
           printf '+15\n' > "$rtc/wakealarm" &&
           test -n "$(cat "$rtc/wakealarm")"; then
            echo ZUNO_RC2_ARM_RTC_ARMED
        else
            echo ZUNO_RC2_ARM_RTC_UNAVAILABLE
        fi
        ;;
    locked-account|expired-account)
        test ! -e /run/rc2-shadow
        sha256sum /etc/shadow >/run/rc2-shadow.sha256
        umask 077
        awk -F: -v action="$1" 'BEGIN{OFS=FS}
            $1=="zuno" {if(action=="locked-account") $2="!" $2; else $8=1} {print}' \
            /etc/shadow >/run/rc2-shadow
        mount --bind /run/rc2-shadow /etc/shadow
        ;;
    restore-account)
        umount /etc/shadow
        sha256sum -c /run/rc2-shadow.sha256
        rm /run/rc2-shadow /run/rc2-shadow.sha256
        ;;
    active)
        /usr/lib/zunoos/zuno-session-resources admit
        cat /run/zuno-login/active >/run/a22-old-generation
        owner >/run/rc2-old-owner
        "$probe" duplicate
        ;;
    no-ack)
        compositor=$(systemctl show --property=MainPID --value zuno-session.service)
        test "$compositor" -gt 1
        kill -STOP "$compositor"
        trap 'kill -CONT "$compositor"' EXIT
        # Exercise the actual systemd-suspend dependency with a compositor that cannot reply.
        if timeout 24 systemctl start systemd-suspend.service; then exit 1; fi
        test "$(systemctl show --value --property=Result zuno-sleep-guard.service)" = exit-code
        test "$(systemctl show --value --property=ActiveState systemd-suspend.service)" = inactive
        test ! -e /run/zuno-sleep
        kill -CONT "$compositor"
        trap - EXIT
        systemctl reset-failed zuno-sleep-guard.service
        ;;
    hold)
        systemd-run --quiet --unit=zuno-rc2-qa-hold --property=Requires=zuno-sleep-guard.service \
            --property=After=zuno-sleep-guard.service /usr/bin/sleep 90
        for _ in $(seq 1 60); do
            if systemctl is-active --quiet zuno-rc2-qa-hold.service && test -d /run/zuno-sleep; then
                printf 'ZUNO_RC2_AUTH_%s_PASS\n' "$1"
                exit 0
            fi
            sleep .2
        done
        exit 1
        ;;
    release)
        test -d /run/zuno-sleep
        systemctl stop zuno-rc2-qa-hold.service
        for _ in $(seq 1 25); do
            test -d /run/zuno-sleep || break
            sleep .2
        done
        test ! -e /run/zuno-sleep
        test "$(owner)" = "$(cat /run/rc2-old-owner)"
        cmp /run/zuno-login/active /run/a22-old-generation
        ;;
    crash-owner)
        pid=$(owner)
        test "$pid" = "$(cat /run/rc2-old-owner)"
        kill -KILL "$pid"
        ;;
    closed)
        test ! -e "/proc/$(cat /run/rc2-old-owner)"
        test ! -e /run/zuno-login/active
        test ! -e /run/zuno-login/dirty
        if /usr/lib/zunoos/zuno-session-resources admit; then exit 1; fi
        test "$(systemctl show --value --property=MainPID zuno-app.service)" = 0
        test "$(systemctl show --value --property=MainPID zuno-portal.service)" = 0
        ;;
    relogin)
        /usr/lib/zunoos/zuno-session-resources admit
        if cmp -s /run/zuno-login/active /run/a22-old-generation; then exit 1; fi
        "$probe" stale-controls
        "$probe" stale-portal
        ;;
    *) exit 2;;
esac
printf 'ZUNO_RC2_AUTH_%s_PASS\n' "$1"
