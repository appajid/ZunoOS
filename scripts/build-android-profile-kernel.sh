#!/bin/bash
set -euo pipefail
label=$1
case "$label" in
    amd64) arch=x86; target=bzImage; image=arch/x86/boot/bzImage ;;
    arm64) arch=arm64; target=Image; image=arch/arm64/boot/Image ;;
    *) exit 64 ;;
esac
sdk=/var/tmp/zuno-compiler.m4-arm64
out=/kernel734-out-$label
test -f "$sdk$out/.config"
test -f "$sdk/zuno-kernel734/Makefile"
public=/alpha/$label/android-kernel
if [[ ${2:-} = network ]]; then public=/alpha/r4/$label/android-kernel; fi
mkdir -p "$public"
cp "$sdk$out/.config" "$public/config.before"
mountpoint -q "$sdk/proc" || mount -t proc proc "$sdk/proc"
# The compiler disk is a throwaway QEMU snapshot. Preserve the matching base module ABI.
chroot "$sdk" /zuno-kernel734/scripts/config --file "$out/.config" \
    -e ANDROID_BINDER_IPC -e ANDROID_BINDERFS -e OVERLAY_FS -e VETH -e BRIDGE
if [[ ${2:-} = network ]]; then
    # Even offline, Android netd requires netfilter netlink and XFRM sockets.
    options=(XFRM_USER DUMMY NETFILTER_NETLINK_LOG NF_CONNTRACK NF_NAT NETFILTER_XTABLES NETFILTER_XTABLES_LEGACY
             IP_NF_IPTABLES IP_NF_IPTABLES_LEGACY IP_NF_FILTER IP_NF_MANGLE IP_NF_RAW IP_NF_NAT
             IP6_NF_IPTABLES IP6_NF_IPTABLES_LEGACY IP6_NF_FILTER IP6_NF_MANGLE IP6_NF_RAW IP6_NF_NAT
             NETFILTER_XT_MATCH_OWNER NETFILTER_XT_MATCH_MARK NETFILTER_XT_MATCH_CONNTRACK
             NETFILTER_XT_MATCH_QUOTA NETFILTER_XT_MATCH_BPF NETFILTER_XT_TARGET_MARK
             NETFILTER_XT_TARGET_NFLOG NETFILTER_XT_TARGET_TCPMSS NET_CLS_BPF)
    for option in "${options[@]}"; do
        chroot "$sdk" /zuno-kernel734/scripts/config --file "$out/.config" -e "$option"
    done
fi
chroot "$sdk" make -s -C /zuno-kernel734 O="$out" ARCH="$arch" LLVM=-19 olddefconfig
if [[ ${2:-} = network ]]; then
    for option in XFRM_USER NETFILTER_NETLINK_LOG DUMMY; do
        grep -Fx "CONFIG_$option=y" "$sdk$out/.config"
    done
fi
grep -Fx 'CONFIG_ANDROID_BINDER_IPC=y' "$sdk$out/.config"
grep -Fx 'CONFIG_ANDROID_BINDERFS=y' "$sdk$out/.config"
chroot "$sdk" make -s -C /zuno-kernel734 O="$out" ARCH="$arch" LLVM=-19 -j3 "$target"
cp "$sdk$out/$image" "$public/vmlinuz"
cp "$sdk$out/.config" "$public/config"
sha256sum "$public"/{vmlinuz,config} > "$public/sha256.txt"
