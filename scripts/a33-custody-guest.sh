#!/bin/bash
set -Eeuo pipefail
umask 077
trap 'printf "CUSTODY_ERROR %s line=%s\n" "$phase" "$LINENO"' ERR

read_media() {
    local size
    size=$(head -c 12 "$1")
    [[ $size =~ ^[0-9]{12}$ ]]
    (( 10#$size > 0 && 10#$size <= 524288 ))
    dd if="$1" of="$2" iflag=skip_bytes,count_bytes skip=512 count="$((10#$size))" status=none
    [[ $(wc -c < "$2") -eq $((10#$size)) ]]
}

write_media() {
    local size
    size=$(wc -c < "$2")
    (( size > 0 && size <= 524288 ))
    printf '%012d' "$size" | dd of="$1" bs=512 conv=sync,notrunc status=none
    dd if="$2" of="$1" bs=512 seek=1 conv=notrunc,fsync status=none
    read_media "$1" medium-copy
    cmp "$2" medium-copy
    rm medium-copy
}

gen_key() {
    openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 \
        -aes-256-cbc -pass "file:$2" -out "$1" 2>/dev/null
    [[ $(head -n 1 "$1") == '-----BEGIN ENCRYPTED PRIVATE KEY-----' ]]
}

prove_key() {
    openssl pkey -in "$1" -passin "file:$2" -pubout > key.pub
    openssl x509 -in "$3" -pubkey -noout | cmp key.pub -
}

export_public() {
    printf 'CUSTODY_PUBLIC %s %s\n' "$1" "$(base64 -w0 "$1")"
}

sha() {
    sha256sum "$1" | cut -d ' ' -f 1
}

phase=$1
test -e /proc/net/dev || mount -t proc proc /proc
[[ $(awk 'NR > 2 { sub(/:$/, "", $1); print $1 }' /proc/net/dev) == lo ]]
if grep -Eq ' - (9p|virtiofs) ' /proc/self/mountinfo; then exit 1; fi
[[ -b /dev/vda && -b /dev/vdb && ! -b /dev/vdd ]]
printf 'CUSTODY_MEDIA %s vdb_sectors=%s\n' "$phase" "$(cat /sys/class/block/vdb/size)"
[[ $(cat /sys/class/block/vdb/size) -eq 2048 ]]
mkdir /custody
mount -t tmpfs -o size=8m,nosuid,nodev,mode=0700 tmpfs /custody
cd /custody
printf 'CUSTODY_GUEST %s %s loopback-only no-guest-shares (%s)\n' \
    "$phase" "$(uname -m)" "$(openssl version)"
printf 'CUSTODY_INPUT %s\n' "$phase"

case "$phase" in
token)
    [[ ! -b /dev/vdc ]]
    IFS= read -r recovery_pass
    printf '%s\n' "$recovery_pass" > recovery.pass
    unset recovery_pass
    gen_key recovery.pem recovery.pass
    openssl req -new -x509 -sha256 -days 14 -key recovery.pem \
        -passin file:recovery.pass -subj '/CN=ZunoOS isolated test recovery recipient' \
        -addext 'keyUsage=critical,keyEncipherment' -out recovery.crt
    write_media /dev/vdb recovery.pem
    export_public recovery.crt
    printf 'CUSTODY_PASS encrypted_recovery_token\n'
    ;;
sign)
    [[ ! -b /dev/vdc ]]
    IFS= read -r ca_pass
    IFS= read -r signing_pass
    IFS= read -r cert_base64
    printf '%s\n' "$ca_pass" > ca.pass
    printf '%s\n' "$signing_pass" > signing.pass
    printf '%s' "$cert_base64" | base64 -d > recovery.crt
    unset ca_pass signing_pass cert_base64
    gen_key ca.pem ca.pass
    gen_key signing.pem signing.pass
    openssl req -new -x509 -sha256 -days 14 -key ca.pem -passin file:ca.pass \
        -subj '/CN=ZunoOS isolated test signing CA' \
        -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' \
        -addext 'keyUsage=critical,keyCertSign,cRLSign' -out ca.crt
    openssl req -new -sha256 -key signing.pem -passin file:signing.pass \
        -subj '/CN=ZunoOS isolated test release signer' -out signing.csr
    cat > signing.ext <<'EXT'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,codeSigning
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always
EXT
    openssl x509 -req -sha256 -days 14 -in signing.csr -CA ca.crt -CAkey ca.pem \
        -passin file:ca.pass -extfile signing.ext -out signing.crt 2>/dev/null
    openssl verify -x509_strict -trusted ca.crt signing.crt >/dev/null
    printf 'ZunoOS isolated custody test approval v1\n' > approval.txt
    openssl cms -sign -binary -md sha256 -in approval.txt -signer signing.crt \
        -inkey signing.pem -passin file:signing.pass -outform DER -out approval.cms
    tar -cf backup.tar ca.crt ca.pem signing.crt signing.pem
    openssl cms -encrypt -binary -aes-256-gcm -in backup.tar \
        -outform DER -out backup.cms recovery.crt
    write_media /dev/vdb backup.cms
    printf 'CUSTODY_BACKUP_SHA256 %s\n' "$(sha backup.cms)"
    printf 'CUSTODY_ARCHIVE_SHA256 %s\n' "$(sha backup.tar)"
    for file in ca.crt signing.crt approval.txt approval.cms; do export_public "$file"; done
    printf 'CUSTODY_PASS encrypted_signing_backup\n'
    ;;
restore)
    [[ -b /dev/vdc && $(cat /sys/class/block/vdb/ro) == 1 && $(cat /sys/class/block/vdc/ro) == 1 ]]
    IFS= read -r recovery_pass
    IFS= read -r ca_pass
    IFS= read -r signing_pass
    IFS= read -r cert_base64
    IFS= read -r expected_sha
    printf '%s\n' "$recovery_pass" > recovery.pass
    printf '%s\n' "$ca_pass" > ca.pass
    printf '%s\n' "$signing_pass" > signing.pass
    printf '%s' "$cert_base64" | base64 -d > recovery.crt
    unset recovery_pass ca_pass signing_pass cert_base64
    read_media /dev/vdb recovery.pem
    read_media /dev/vdc backup.cms
    prove_key recovery.pem recovery.pass recovery.crt
    printf '%s\n' 'intentionally incorrect test unlock' > wrong.pass
    if openssl cms -decrypt -binary -inform DER -in backup.cms -recip recovery.crt \
         -inkey recovery.pem -passin file:wrong.pass -out rejected.tar 2>/dev/null; then exit 1; fi
    rm -f rejected.tar
    printf 'CUSTODY_PASS wrong_recovery_unlock_refused\n'
    # Add one byte to the last byte modulo 256, changing the GCM authentication tag.
    size=$(wc -c < backup.cms)
    tag_offset=$((size - 1))
    tag_byte=$(od -An -tu1 -j "$tag_offset" -N1 backup.cms)
    cp backup.cms tampered.cms
    printf '%b' "\\$(printf '%03o' "$(((tag_byte + 1) % 256))")" | \
        dd of=tampered.cms bs=1 seek="$tag_offset" conv=notrunc status=none
    if openssl cms -decrypt -binary -inform DER -in tampered.cms -recip recovery.crt \
         -inkey recovery.pem -passin file:recovery.pass -out rejected.tar 2>/dev/null; then exit 1; fi
    rm -f rejected.tar
    printf 'CUSTODY_PASS tampered_backup_refused\n'
    openssl cms -decrypt -binary -inform DER -in backup.cms -recip recovery.crt \
        -inkey recovery.pem -passin file:recovery.pass -out backup.tar
    [[ $(sha backup.tar) == "$expected_sha" ]]
    [[ $(tar -tf backup.tar) == $'ca.crt\nca.pem\nsigning.crt\nsigning.pem' ]]
    tar -xf backup.tar --no-same-owner --no-same-permissions
    prove_key ca.pem ca.pass ca.crt
    prove_key signing.pem signing.pass signing.crt
    openssl verify -x509_strict -trusted ca.crt signing.crt >/dev/null
    printf 'CUSTODY_PASS exact_archive_and_both_keys_restored\n'
    if openssl cms -decrypt -binary -inform DER -in backup.cms -recip signing.crt \
         -inkey signing.pem -passin file:signing.pass -out rejected.tar 2>/dev/null; then exit 1; fi
    rm -f rejected.tar
    printf 'CUSTODY_PASS wrong_recipient_refused\n'
    if openssl pkey -in signing.pem -passin file:wrong.pass -noout 2>/dev/null; then exit 1; fi
    printf 'CUSTODY_PASS wrong_signing_unlock_refused\n'
    printf 'ZunoOS isolated custody recovery proof v1\n' > recovery-proof.txt
    openssl cms -sign -binary -md sha256 -in recovery-proof.txt -signer signing.crt \
        -inkey signing.pem -passin file:signing.pass -outform DER -out recovery-proof.cms
    for file in recovery-proof.txt recovery-proof.cms; do export_public "$file"; done
    printf 'CUSTODY_PASS recovered_signer_produced_signature\n'
    ;;
*) exit 1 ;;
esac

cd /
umount /custody
printf 'CUSTODY_DONE %s\n' "$phase"
