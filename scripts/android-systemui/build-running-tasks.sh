#!/bin/bash
set -euo pipefail
cd /srv/zuno-build/incr/launcher
original=1b1c916340d56b793b345cffba271a5e24869013ed31aa5c8818e7bc30136a38
signer=a40da80a59d170caa950cf15c18c454d47a39b26989d8b640ecd745ba71bf5dc
for arch in amd64 arm64; do echo "$original  $arch.apk" | sha256sum -c -; done
apksigner verify --print-certs amd64.apk | grep -Fx "Signer #1 certificate SHA-256 digest: $signer"
t=$(mktemp -d)
trap 'rm -r "$t"' EXIT
mkdir -p "$t"/{classes,helper,changed}
javac --release 8 -d "$t/classes" ZunoRunningTasks.java
cat > "$t/Test.java" <<'JAVA'
import com.android.quickstep.ZunoRunningTasks;
import java.util.*;
public class Test {
    public static void main(String[] args) {
        if (!ZunoRunningTasks.asList(null).isEmpty() || !ZunoRunningTasks.asList(new Object[0]).isEmpty()) throw new AssertionError();
        String[] tasks={"first","second"};
        List<String> live=ZunoRunningTasks.asList(tasks);
        if (!live.equals(Arrays.asList(tasks))) throw new AssertionError();
        live.set(0,"updated");
        if (!"updated".equals(tasks[0])) throw new AssertionError("Lost array-backed semantics");
        System.out.println("Passed null, empty, populated, and write-through list tests");
    }
}
JAVA
javac -cp "$t/classes" -d "$t/classes" "$t/Test.java"
java -cp "$t/classes" Test
java -cp ../d8.jar com.android.tools.r8.D8 --min-api 33 --output "$t/helper" "$t/classes/com/android/quickstep/ZunoRunningTasks.class"
cp='/usr/share/java/dexlib2.jar:/usr/share/java/guava.jar:/usr/share/java/jsr305.jar'
javac -cp "$cp" -d "$t/classes" ../compiler/DexWriter.java LinkRunningTasks.java
for part in $(unzip -Z1 amd64.apk | grep -E '^classes[0-9]*\.dex$'); do
    unzip -p amd64.apk "$part" > "$t/$part"
    if grep -aqF 'Lcom/android/quickstep/SystemUiProxy;' "$t/$part"; then java -Xmx3g -cp "$t/classes:$cp" LinkRunningTasks "$t/$part" "$t/changed/$part"; fi
done
test "$(find "$t/changed" -name '*.dex' | wc -l)" -eq 1
python3 - "$t" <<'PY'
from pathlib import Path
import sys,zipfile as z,re
w=Path(sys.argv[1])
with z.ZipFile('amd64.apk') as src,z.ZipFile(w/'unsigned.apk','w',allowZip64=False) as dst:
    assert 'classes8.dex' not in src.namelist()
    for entry in src.infolist():
        if re.fullmatch(r'META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))',entry.filename,re.I): continue
        alt=w/'changed'/entry.filename
        dst.writestr(entry,alt.read_bytes() if alt.is_file() else src.read(entry))
    dst.write(w/'helper/classes.dex','classes8.dex',compress_type=src.getinfo('classes.dex').compress_type)
PY
zipalign -f 4 "$t/unsigned.apk" "$t/aligned.apk"
key=/srv/zuno-build/src/build/make/target/product/security/testkey
apksigner sign --key "$key.pk8" --cert "$key.x509.pem" --v4-signing-enabled false --out "$t/signed.apk" "$t/aligned.apk"
apksigner verify --verbose --print-certs "$t/signed.apk" > launcher-cert.txt
grep -Fx "Signer #1 certificate SHA-256 digest: $signer" launcher-cert.txt
zipalign -c 4 "$t/signed.apk"
test ! -e TrebuchetQuickStep.apk
cp "$t/signed.apk" TrebuchetQuickStep.apk
sha256sum TrebuchetQuickStep.apk > launcher.sha256
cat launcher.sha256
