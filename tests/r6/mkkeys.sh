set -e
mkdir -p "$ZUNO_LAB/keys"; cd "$ZUNO_LAB/keys"
for w in good other; do mkdir -p $w; cd $w
openssl req -x509 -newkey rsa:4096 -nodes -keyout ca.key -out ca.pem -days 30 -subj "/CN=ZunoOS THROWAWAY $w CA" -addext basicConstraints=critical,CA:TRUE,pathlen:0 -addext keyUsage=critical,keyCertSign,cRLSign -addext extendedKeyUsage=codeSigning 2>/dev/null
openssl req -newkey rsa:4096 -nodes -keyout leaf.key -out l.csr -subj "/CN=ZunoOS THROWAWAY $w leaf" 2>/dev/null
printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=critical,codeSigning\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid\n' > e
openssl x509 -req -in l.csr -CA ca.pem -CAkey ca.key -set_serial 7 -days 20 -extfile e -out leaf.pem 2>/dev/null
: > idx; echo 01 > crlnum; printf '[ca]\ndefault_ca=d\n[d]\ndatabase=idx\ncrlnumber=crlnum\ndefault_md=sha256\ndefault_crl_days=20\ncrl_extensions=x\n[x]\nauthorityKeyIdentifier=keyid\n' > c.cnf
openssl ca -gencrl -config c.cnf -cert ca.pem -keyfile ca.key -out crl.pem 2>/dev/null; cat ca.pem crl.pem > keyring.pem; cd ..; done
fp(){ openssl x509 -in $1 -outform DER | sha256sum | cut -c1-64; }
C=$(fp good/ca.pem); F=$(fp good/leaf.pem)
printf '#pragma once\nstruct ManagedAlphaPins { const char* ca; const char* leaf; };\n' > managed-alpha-pins.h
for r in update rescue bootstrap; do printf 'inline constexpr ManagedAlphaPins managed_alpha_%s{"%s","%s"};\n' $r $C $F >> managed-alpha-pins.h; done
