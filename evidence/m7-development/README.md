# M7 development and rejected pilots

These traces are diagnostic and excluded from accepted performance statistics.

- pilot1: real Wine Wayland initialization displayed, but the service lacked a
  writable font cache. Rejected; a dedicated CacheDirectory/HOME corrected it.
- pilot2: writable cache fixed. The vendor installer was invoked by Unix path
  after removal of Wine's Z drive. It did not produce the expected app files.
  Diagnostic backup attempts did not yield an inspectable image; no result is
  claimed from them. The installer is now copied into the private C drive first.
- pilot3: official 7-Zip 26.06 x64 installer succeeded; Windows File Manager
  visibly saved result.zip and reopened it with sample.txt. This manual pilot
  established the input workflow, not resource acceptance or full uninstall.
  Missing window-button symbols motivated adding the small fonts-wine package.
- pilot4 and subsequent full pilots use the root collector and actual guest
  input. Passing and failing traces remain separate from the accepted cohort.

Wine initialization emits upstream unsupported-component diagnostics (including
32-bit helpers absent from this explicitly 64-bit-only payload). Acceptance must
retain and classify those messages, not claim a completely clean Wine runtime.

The full pilots also exposed shell-function variable scope corrupting the prefix
size path, split journal writes in PE-header diagnostics, and a working directory
outside C after removal of Z. These collector/launcher issues were corrected.
Pilot4 used an incorrect Insert shortcut. Pilot5 showed a real Add dialog but
its old-color detector rejected the updated font/theme palette. Direct launch
with the vendor's saved maximized preference replaces start.exe helpers, whose
aggregate idle PSS exceeded the original 128 MiB gate. The gate is retained.

Pilot6 completed the whole functional lifecycle, preserved the archive, removed
registration/app files and finished with zero compatibility processes. It was
rejected by the unchanged cleanup RAM gate: initial median 199.414 MiB versus
233.363 MiB after uninstall (+33.949 MiB, above 32). Aggregate warm PSS was
125.096 MiB after eliminating start.exe helpers. The forced wineboot -u on a
fresh prefix was replaced with --init to avoid an unnecessary forced update.

Pilot7 completed functionality but --init left overlapping services from the
initialization session: 13 warm processes, unstable RAM and 153.20 MiB aggregate
PSS. It was rejected. Pilot8 explicitly ends that initialization session before
installation. The final protocol adds a fourth RAM phase after profile reset,
while retaining/reporting the post-uninstall phase. User data is moved outside
the prefix before reset. The original post-uninstall +32 MiB target is recorded
as unmet; no cache-dropping operation or hidden reclassification is used.

Pilot8 passed the four-phase RAM gates and full lifecycle, but warm PSS was
137.68 MiB against 128 MiB. It remains rejected. Its retained-prefix RAM was
234.56 MiB, versus 208.63 MiB after explicit profile reset (initial 207.55 MiB).
Unused Winebus/WineUSB drivers are disabled in the next archive-only profile;
Windows USB/HID compatibility is excluded. The initial registry-key quoting typo
was corrected before the final3 image copied the workflow. The read-only audit
compares the installed script and input hashes against the corrected source.
The final2 build also removes about 87 MiB of downloaded package indexes.

Pilot9 again completed the functional workflow but did not meet the original
PSS target (137.55 MiB). Disabling device drivers did not reduce the measured
process footprint, so that workaround was removed. Final5 uses the working
vendor profile with serial initialization and records the 128 MiB PSS target
as explicitly unmet. It does not claim all original resource targets passed.
The final native-state denial fixture is created before the worker, so an absent
file cannot masquerade as an access denial. All final5 production hashes and
installed scripts were checked before the accepted cohort.
