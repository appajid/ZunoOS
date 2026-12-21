# F1 · 7-Zip memory comparison

QA only. Requires the ZunoOS project checkout on the original Mac, the 1.3.16
package and QA configuration, QEMU HVF, Pillow, OCR and the intact FEX trial
from ../fex-7zip. No physical devices are under test. Do not run the guest
scripts on the host or on an installed desktop.

## Staging

Use the project storage check and verify the Seagate mount. The original
ZunoOS-fex-wine-r1 directory stays intact. Its arm64/cold2-fixture.qcow2
already contains the installed app, Wine state and ZIP. Keep the full backing
chain frozen. The VM reads the old windows.squashfs and uses a new child for
each label. Under /Volumes/Seagate/ZunoOS-f1-r1, payload holds a copy of
the prior payload, memory.sh and the exact matching test zram.ko. The runner
checks the hashes of the staged files and the release pins.

The module build requires a fresh disposable child of the project's ARM64
compiler with the 7.3.4 kernel source, output tree and LLVM 19. Share only
the Seagate module staging folder at /f1 in that compiler guest. Supply
target.config from build/desktop-app-integration-r1/r4/arm64/android-kernel/config
and Module.symvers from build/kernel-7.3.4-arm64 along with build-module.sh.
Mount proc and run bash /f1/build-module.sh inside the disposable guest.
Kbuild may change the output symbol table for a single-module target.
Use the original complete matching symbol table for each build. Check the
configuration diff, vermagic and digest before staging. An unexpected
module digest stops the runner. Never ship this test module.

## Repeat from the project root

Use fresh trial numbers and run sequentially. Each child uninstalls its
own copy of 7-Zip after extracting the test file. A timeout remains a failed
trial. Preserve the first failed baseline and checkpoint in the evidence set.

```sh
python3 scripts/start-storage-builder.py --check-storage
python3 -Bu scripts/f1-7zip.py off-0-5 zstd-384-4 lzo-rle-384-4 zstd-0-2
python3 -B scripts/f1/audit.py build/f1-r1
```

Labels encode compressor, service MemoryHigh in MiB (zero leaves it unset)
and trial. The soft limit is applied by staging the service under /run.
All compressed trials use a 512 MiB logical device with no disk writeback.
The hard service cap stays at 768 MiB. This is a one-app experiment with
guest-wide swap, so avoid extrapolating to simultaneous applications.

For a new evidence version, use a new results directory and retain the
original before running check-disks.py or the audit with --write. They
write parent-readback.json or summary.json and trials.csv respectively.
The audit checks both samples and aligns the archive listing against the
prior reference. It requires every completed trial to pass and explicitly
records the initial off-0-1 focus timeout. New failures stop the audit.
