#!/bin/bash
# Verify a bounded public-only enrollment package using a separately pinned manifest.
set -euo pipefail
export LC_ALL=C
directory=$1
expected=$2
channel=$3
nonce=$4
cd "$directory"
[[ $expected =~ ^[0-9a-f]{64}$ && $nonce =~ ^[0-9a-f]{64}$ ]]
[[ $channel == managed-alpha || $channel == qualification ]]
check_file() {
    [[ -f $1 && ! -L $1 && -s $1 && $(wc -c < "$1") -le 16384 ]]
}
check_file enrollment.txt
printf '%s  enrollment.txt\n' "$expected" | sha256sum --check --status
roles=(update rescue bootstrap)
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
{
    printf 'ZUNOOS_ENROLLMENT_V1\nchannel=%s\narchitectures=amd64,arm64\nnonce=%s\n' "$channel" "$nonce"
    for role in "${roles[@]}"; do
        for part in ca.pem leaf.pem crl.pem; do
            check_file "$role/$part"
            sha256sum "$role/$part"
        done
        check_file "$role/proof.cms"
    done
} > "$scratch/reconstructed"
cmp enrollment.txt "$scratch/reconstructed"

for role in "${roles[@]}"; do
    ca="$role/ca.pem"
    leaf="$role/leaf.pem"
    crl="$role/crl.pem"
    [[ $(openssl x509 -in "$ca" -noout -subject -nameopt RFC2253) == "subject=CN=ZunoOS $channel $role CA" ]]
    [[ $(openssl x509 -in "$leaf" -noout -subject -nameopt RFC2253) == "subject=CN=ZunoOS $channel $role signer" ]]
    [[ $(openssl x509 -in "$ca" -noout -ext basicConstraints) == $'X509v3 Basic Constraints: critical\n    CA:TRUE, pathlen:0' ]]
    [[ $(openssl x509 -in "$leaf" -noout -ext basicConstraints) == $'X509v3 Basic Constraints: critical\n    CA:FALSE' ]]
    [[ $(openssl x509 -in "$leaf" -noout -ext extendedKeyUsage) == $'X509v3 Extended Key Usage: critical\n    Code Signing' ]]
    [[ $(openssl x509 -in "$ca" -noout -ext keyUsage) == $'X509v3 Key Usage: critical\n    Certificate Sign, CRL Sign' ]]
    [[ $(openssl x509 -in "$leaf" -noout -ext keyUsage) == $'X509v3 Key Usage: critical\n    Digital Signature' ]]
    for cert in "$ca" "$leaf"; do
        openssl x509 -in "$cert" -noout -text > "$scratch/cert"
        grep -q 'Public Key Algorithm: rsaEncryption' "$scratch/cert"
        grep -q 'Public-Key: (4096 bit)' "$scratch/cert"
        openssl x509 -in "$cert" -noout -pubkey | openssl pkey -pubin -outform DER > "$scratch/key"
        sha256sum < "$scratch/key" >> "$scratch/key-hashes"
    done
    openssl verify -x509_strict -check_ss_sig -trusted "$ca" "$ca" >/dev/null
    openssl verify -x509_strict -check_ss_sig -crl_check -trusted "$ca" -CRLfile "$crl" "$leaf" >/dev/null
    # Check the chain, CRL, and exact code-signing purpose above. For CMS, restrict
    # signers to the approved public leaf instead of accepting embedded certs.
    openssl cms -verify -binary -inform DER -in "$role/proof.cms" -content enrollment.txt \
        -purpose any -x509_strict -nointern -certfile "$leaf" -no-CApath -no-CAstore \
        -CAfile "$ca" -out /dev/null 2>/dev/null
done
[[ $(sort -u "$scratch/key-hashes" | wc -l) -eq 6 ]]
printf 'ENROLLMENT_VERIFIED %s %s\n' "$channel" "$expected"
