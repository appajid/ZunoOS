#!/bin/bash
# Verify the reviewed release content and, when provided, its production index CMS.
set -euo pipefail
export LC_ALL=C
arch=$1
index_sha=$2
checksums_sha=$3
enrollment_sha=$4
phase=$5
marker=${6:-ZUNO_RC1}
case "$marker" in ZUNO_RC1|ZUNO_RC2_R2|ZUNO_1311_R1|ZUNO_1312_R1|ZUNO_1312_R2|ZUNO_1313_R1|ZUNO_1314_R1|ZUNO_1319_R1|ZUNO_1319_R2|ZUNO_1319_R3|ZUNO_1319_R4|ZUNO_1319_R5) ;; *) exit 2;; esac

case "$arch" in
    amd64) [[ $(uname -m) == x86_64 ]];;
    arm64) [[ $(uname -m) == aarch64 ]];;
    *) exit 2;;
esac
[[ $(awk 'NR > 2 { sub(/:$/, "", $1); print $1 }' /proc/net/dev) == lo ]]
for dir in /mnt/alpha-package /mnt/enrolled-public; do
    options=$(findmnt -n -o OPTIONS "$dir")
    [[ ,$options, == *,ro,* ]]
done
cd /mnt/alpha-package
printf '%s  release-index.json\n%s  SHA256SUMS\n' "$index_sha" "$checksums_sha" | sha256sum --check --status

trust=/mnt/enrolled-public
manifest="$trust/enrollment.txt"
printf '%s  %s\n' "$enrollment_sha" "$manifest" | sha256sum --check --status
grep -Fxq 'channel=managed-alpha' "$manifest"
cd "$trust"
for item in bootstrap/ca.pem bootstrap/leaf.pem bootstrap/crl.pem; do
    grep -Fxq "$(sha256sum "$item")" "$manifest"
done
ca="$trust/bootstrap/ca.pem"
leaf="$trust/bootstrap/leaf.pem"
crl="$trust/bootstrap/crl.pem"
[[ $(openssl x509 -in "$leaf" -noout -ext extendedKeyUsage) == $'X509v3 Extended Key Usage: critical\n    Code Signing' ]]
openssl verify -x509_strict -check_ss_sig -crl_check -trusted "$ca" -CRLfile "$crl" "$leaf"
case "$phase" in
    signed)
        openssl cms -cmsout -inform DER -in /run/zuno-rc1/release-index.cms -print > /run/zuno-rc1/cms-shape
        grep -Fq 'eContent: <ABSENT>' /run/zuno-rc1/cms-shape
        grep -Fq 'algorithm: sha256' /run/zuno-rc1/cms-shape
        check_signature() {
            openssl cms -verify -binary -inform DER -x509_strict -purpose any -nointern \
                -no-CApath -no-CAstore -CAfile "$ca" -certfile "$leaf" \
                -in /run/zuno-rc1/release-index.cms -content "$1" -out /dev/null
        }
        check_signature /mnt/alpha-package/release-index.json
        echo "${marker}_PRODUCTION_INDEX_VERIFIED $arch $index_sha"
        cp /mnt/alpha-package/release-index.json /run/zuno-rc1/altered.json
        printf '\n' >> /run/zuno-rc1/altered.json
        if [[ $marker == ZUNO_1319_R[12345] ]]; then
            sha256sum /run/zuno-rc1/release-index.cms /run/zuno-rc1/altered.json
            if check_signature /run/zuno-rc1/altered.json 2>/run/zuno-rc1/refusal.log; then exit 1; fi
            cat /run/zuno-rc1/refusal.log
            grep -Fq 'CMS_verify:content verify error' /run/zuno-rc1/refusal.log
        elif check_signature /run/zuno-rc1/altered.json; then
            exit 1
        fi
        echo "${marker}_ALTERED_INDEX_REFUSED $arch"
        ;;
    preflight)
        test ! -e /run/zuno-rc1/release-index.cms
        test ! -e /mnt/alpha-package/release-index.cms
        if [[ $marker == ZUNO_1319_R[12345] ]]; then
            cat /proc/partitions
            [[ "$(cat /sys/block/vda/serial)" == zuno-stage ]]
            [[ "$(cat /sys/block/vdb/serial)" == zuno-installer ]]
            for part in /dev/vdb3 /dev/vdb4; do
                [[ "$(blockdev --getro "$part")" == 1 ]]
                if findmnt -rn -S "$part"; then exit 1; fi
                e2fsck -fn "$part"
            done
            echo "${marker}_READONLY_EXT4_VERIFIED $arch"
        fi
        echo "${marker}_WAITING_FOR_PRODUCTION_SIGNATURE $arch"
        ;;
    *) exit 2;;
esac
cd /mnt/alpha-package
# The host checked that the frozen checksum projection equals the reviewed
# index. Stream this guest's media and all shared support files.
awk -v arch="$arch" '$2 !~ /^media\// || $2 ~ ("^media/" arch "/")' SHA256SUMS | sha256sum --check --strict
echo "${marker}_CONTENT_VERIFIED $arch $phase"
