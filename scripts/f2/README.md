# F2 • ARM64 7-Zip and native apps

This experiment uses only disposable ARM64 QEMU guests and a QA add-on.
See ../f1/README.md for the original signed guest and frozen disk chain.
Use the original Mac with QEMU HVF, Python, Pillow, Tesseract and project
QA access. Do not edit signed media or run the guest scripts on the host.

## Reproduce

1. Verify the original storage mapping and the two F2 mounts. The Seagate
   directory is ZunoOS-f2-r1. HD2 holds ZunoOS/build/f2-r1. Keep existing
   evidence immutable. Use fresh paths for independent evidence sets.
2. Reuse the saved stage for repeat trials. For a new set, create the payload
   and arm64 subdirectories on Seagate and arm64 on HD2, and run fixtures.py
   once. It streams small deterministic members into two ZIPs and verifies
   every member before recording the manifest. The two original ZIP hashes
   and the matching module hashes are in the evidence.
3. The separate compiler VM used a child of nova-builder-overlay2.qcow2
   without networking. Share only the module directory at /f2. Inside the
   ARM64 compiler chroot mount the project amd64 SDK at /x64 and proc at
   /proc. The inputs are the project Wine 10.0~repack-6 source archives,
   prepare-server.sh and build-server.sh. The preparation script records the
   sequence used, with source hashes pinned for repeat builds. The first
   run used the local archives and checked their hashes against the .dsc.
   Debian's repack lacks a generated Vulkan header required by the full
   makefile generator. The server-only build uses the emitted configuration
   header and targets x86-64 Linux with Clang 19, LLD and the amd64 SDK.
   It does not attempt to rebuild graphics components. This cross-build uses
   an ARM64 configure host. A native amd64 package rebuild needs separate
   qualification before shipping. Use the matching pinned QA binary when
   reproducing measurements. The unmodified source and archives stay separate.
4. With no active test guest, run python3 -B scripts/f2/stage.py. The runner
   checks all input digests and both guest filesystem views. Use fresh labels,
   for example python3 -Bu scripts/f2-7zip.py 64-101 256-101. Each label
   identifies the uncompressed MiB and trial number. Failures retain logs
   and checkpoints. No trial is automatically retried.
5. Run python3 -B scripts/f2/check-disks.py to check completed disks and
   read back the signed payload. Run python3 -B scripts/f2/audit.py to check
   pressure evidence, timings, GUI regions, archive results and native notes.
   The --write option writes metrics.csv after checking disk coverage.
   The audit uses the reviewed 64-13 listing as its image reference.

## Scope

The temporary Wine server change affects the translation test profile alone.
The exit check still escalates if a process fails to finish. A forced exit
fails the trial even if the application printed success. Each workload unit
is a single GUI and sequential Windows CLI jobs in one service with its
own restricted UID. The test request is driven by the QEMU QA console.


Revision 3 passes the fixture names to the Windows CLI in groups of 16 and
flushes the extracted files between groups. Both extraction passes use the
same manifest. This is a bounded workload for known 4 MiB members. It is
not a general archive importer. One large member cannot be subdivided by
this method. The full archive test and rebuild still run as single jobs.
For 256 MiB that means 11 commands, and for 64 MiB it means five.
