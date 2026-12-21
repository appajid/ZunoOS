#!/bin/bash
set -euo pipefail
umask 077
p=/var/tmp/c1-construction-pki-r1
test ! -e "$p";mkdir -m700 "$p"
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out "$p/key.pem" >/dev/null 2>&1
openssl req -new -x509 -sha256 -days 30 -key "$p/key.pem" -subj '/CN=ZunoOS C1 UNTRUSTED DISPOSABLE CONSTRUCTION ONLY' -addext 'basicConstraints=critical,CA:true' -addext 'keyUsage=critical,keyCertSign,digitalSignature' -out "$p/cert.pem"
install -m644 "$p/cert.pem" /mnt/zuno/build/c1-public-r1/construction-cert.pem
printf 'New builder-local construction key only; never trusted by C1 admission; final authority key remains outside all builder shares.\n' > /mnt/zuno/evidence/c1-r1/construction-key-scope.txt
