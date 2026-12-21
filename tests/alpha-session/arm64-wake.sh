#!/bin/sh
# This probe and its state live only in /run of the QA guest.
set -eu
dir=/run/zuno-arm-wake
trace="$dir/tracefs"
stats=/sys/power/suspend_stats/success

case "$1" in
    prepare)
        printf 'ZUNO_ARM_POWER_STATE %s\n' "$(cat /sys/power/state)"
        printf 'ZUNO_ARM_MEM_SLEEP %s\n' "$(cat /sys/power/mem_sleep)"
        for rtc in /sys/class/rtc/rtc*; do
            test -d "$rtc" || continue
            printf 'ZUNO_ARM_RTC %s %s\n' "${rtc##*/}" "$(cat "$rtc/name")"
            if test -w "$rtc/wakealarm"; then echo ZUNO_ARM_RTC_WAKEALARM_PRESENT; fi
        done
        test "$(cat /sys/power/mem_sleep)" = '[s2idle]'
        dmesg -n 7
        mkdir "$trace"
        mount -t tracefs tracefs "$trace"
        test "$(cat "$trace/current_tracer")" = nop
        echo 1 > "$trace/events/power/suspend_resume/enable"
        echo 1 > "$trace/tracing_on"
        cat /proc/sys/kernel/random/boot_id > "$dir/boot-id"
        cat /run/zuno-login/active > "$dir/generation"
        ;;
    keyboard)
        keyboard=
        for product in /sys/bus/usb/devices/*/product; do
            test -r "$product" || continue
            if test "$(cat "$product")" = 'QEMU USB Keyboard'; then
                keyboard=$(readlink -f "${product%/product}")
                break
            fi
        done
        test -n "$keyboard"
        path=$keyboard
        while test "$path" != /sys/devices; do
            if test -w "$path/power/wakeup"; then
                echo enabled > "$path/power/wakeup"
                printf 'ZUNO_ARM_WAKE_ENABLED %s %s\n' "${path##*/}" "$(cat "$path/power/wakeup")"
            fi
            path=${path%/*}
        done
        test "$(cat "$keyboard/power/wakeup")" = enabled
        printf 'ZUNO_ARM_USB_KEYBOARD_ARMED\n'
        ;;
    gpio)
        test -f /sys/firmware/devicetree/base/gpio-keys/poweroff/wakeup-source
        wake=/sys/bus/platform/devices/gpio-keys/power/wakeup
        if ! test -w "$wake"; then modprobe gpio-keys; fi
        echo enabled > "$wake"
        test "$(cat "$wake")" = enabled
        systemd-run --quiet --unit=zuno-qa-power-key-inhibit --property=Type=exec \
            systemd-inhibit --what=handle-power-key --mode=block --who=ZunoOS-wake-QA \
            --why='Virtual power button serves as wake signal' /usr/bin/sleep 240
        for _ in $(seq 1 20); do
            if systemd-inhibit --list --no-pager | grep -Fq ZunoOS-wake-QA; then break; fi
            sleep .2
        done
        systemd-inhibit --list --no-pager | grep -Fq ZunoOS-wake-QA
        echo ZUNO_ARM_GPIO_POWER_KEY_ARMED
        ;;
    rtc)
        for rtc in /sys/class/rtc/rtc*; do
            test -r "$rtc/name" || continue
            if test -w "$rtc/wakealarm" && grep -Fq pl031 "$rtc/name"; then
                echo enabled > "$rtc/device/power/wakeup"
                printf '%s\n' "$rtc" > "$dir/rtc"
                break
            fi
        done
        test -f "$dir/rtc"
        ;;
    uefi)
        test -d /sys/firmware/efi
        printf 'ZUNO_ARM_UEFI_BOOTED %s\n' "$(cat /sys/firmware/efi/fw_platform_size)"
        ;;
    rtc-alarm)
        rtc=$(cat "$dir/rtc")
        echo 0 > "$rtc/wakealarm"
        echo +15 > "$rtc/wakealarm"
        alarm=$(cat "$rtc/wakealarm")
        test -n "$alarm"
        printf 'ZUNO_ARM_RTC_ALARM %s\n' "$alarm"
        ;;
    begin)
        cat "$stats" > "$dir/success"
        : > "$trace/trace"
        ;;
    verify)
        before=$(cat "$dir/success")
        after=$(cat "$stats")
        test "$after" -eq "$((before + 1))"
        cmp "$dir/boot-id" /proc/sys/kernel/random/boot_id
        cmp "$dir/generation" /run/zuno-login/active
        grep -E 'suspend_resume: (machine_suspend|dpm_suspend|dpm_resume)' "$trace/trace"
        grep -Eq 'suspend_resume: machine_suspend\[.*\] begin' "$trace/trace"
        grep -Eq 'suspend_resume: machine_suspend\[.*\] end' "$trace/trace"
        for _ in $(seq 1 40); do
            test -e /run/zuno-sleep || break
            sleep .2
        done
        test ! -e /run/zuno-sleep
        printf 'ZUNO_ARM_SUSPEND_SUCCESS %s %s\n' "$before" "$after"
        if test -r /sys/power/pm_wakeup_irq; then
            irq=$(cat /sys/power/pm_wakeup_irq)
            if test -n "$irq"; then
                awk -v irq="$irq:" '$1 == irq {print "ZUNO_ARM_WAKE_IRQ", $0}' /proc/interrupts
            fi
        fi
        ;;
    finish)
        echo 0 > "$trace/events/power/suspend_resume/enable"
        umount "$trace"
        if systemctl is-active --quiet zuno-qa-power-key-inhibit.service; then
            systemctl stop zuno-qa-power-key-inhibit.service
        fi
        ;;
    *) exit 2 ;;
esac
printf 'ZUNO_ARM_WAKE_%s_READY\n' "$1"
