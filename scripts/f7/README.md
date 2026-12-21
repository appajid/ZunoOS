# F7 · Windows apps in System Settings

This development profile pairs the F7 ARM64 desktop with the exact F6
offline support package. The 1.3.16 release remains separate. The F7
desktop and runtime are for local QEMU qualification only.

## User flow

Attach the approved read-only Windows support volume to the ARM64 guest.
Open System Settings, choose Windows apps (W), choose Install support,
then confirm. The package is verified against the built-in pin. Restart
to enable support. Once installed the support volume can be disconnected.
In Files, double-click the approved 7-Zip x64 installer, confirm and launch
from Apps. Close Windows applications before choosing Remove support.
Restart to reclaim space. Reattach the same package when reinstalling,
then restart and use the existing launcher icon. Reinstallation of 7-Zip
is unnecessary. Removing support keeps the application and user workspace.

## Integration

The Settings app requests only Open on org.zunoos.WindowsSupport1.
The desktop renders confirmation and calls the existing controls socket
with the session generation. The broker allows only state queries and
confirmed transitions, checking outstanding application jobs. The
privileged worker accepts exactly one read-only virtio block device
with serial zuno-fex-runtime and delegates size, digest and atomic
installation checks to the F6 importer. It never receives a user path.
Removal unlinks only the root-owned optional image, withdraws the ready
marker and leaves existing read-only mounts to expire on reboot.
UI actions are blocked until a change is acknowledged. The selected
installation method requires offline media provisioned by the VM operator.

## Reproduction

On the project Mac verify both volume identities, including the HD2
guard in scripts/start-storage-builder.py. The builder creates fresh
compiler and desktop overlays on Seagate and imports only the selected
sources and service definitions. Use a new build number and new labels.
Run the disk verifier separately from application installation to avoid
storage contention. These example commands are for a new test run.

```sh
set -e
python3 -B scripts/start-storage-builder.py --check-storage
python3 -B scripts/f7-build.py 2
python3 -B scripts/f7/verify-disks.py 2
python3 -B scripts/f7-7zip.py 2 trial-import import
python3 -B scripts/f7-7zip.py 2 trial-install install trial-import
python3 -B scripts/f7-7zip.py 2 trial-remove remove trial-install
python3 -B scripts/f7-7zip.py 2 trial-absent absent trial-remove
python3 -B scripts/f7-7zip.py 2 trial-reinstall reinstall trial-absent
python3 -B scripts/f7-7zip.py 2 trial-restore restore trial-reinstall
python3 -B scripts/f7-7zip.py 2 trial-normal normal trial-restore
python3 -B scripts/f7/audit.py 2 trial-import trial-install trial-remove trial-absent trial-reinstall trial-restore trial-normal
```

The test harness uses the retained F6 archive helper in instrumented
guests. Only the first boot stages the installer in Files. Neither
removal nor reinstallation is performed by a QA console command.
Restore resets the original boot configuration before the final
console-free test. Do not publish the development overlays.
