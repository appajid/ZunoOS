from pathlib import Path
import json
r=json.loads(Path('evidence/m14.3-r3/verified-results.json').read_text());assert r['status']=='M14.3 bounded session-runtime isolation verified'
text='''\n\nM14.3 bounded service-account runtime isolation is verified in ten QEMU workflows
across x86-64 and ARM64. Canonical HD2 profiles: build/m143-r3-{arm64,amd64}
and matching stage folders; acceptance:evidence/m14.3-r3/verified-results.json.
Preserve masters, all case disks, bundles, readbacks and original paths. R1
oversized-probe and R2 GUI focus-controller pilots are unaccepted and retained.
R3 corrects controller focus; OS/root/stage bytes remain R2-identical. The Rust
QA helper rebuild has explicit unsafe scope and warnings denied; binary identity
is verified in both ABI SDKs. Canonical helper source:tests/m143/runtime-probe-r3.rs;
agent and boundary shell remain tests/m143/agent-r2.sh and session-isolation-r2.sh.
Config-only zuno-session-isolation0.14.3+qa1 adds private0700 runtime folders and
one mandatory Wayland socket bind for Settings. Compositor restart rebinds the
endpoint; missing source refuses startup. All fifteen inherited project ELFs,
M14.2 updater, kernel, normal initrd and signed M13 drivers remain unchanged.
Actual UID/group denial, GUI grant/reopen/restart, resource limits, recovery,
signed update/fallback/refusal and independent state/payload audits pass. No new
idle daemon. Same-UID clients remain mutually unisolated; session/a11y bus policies
remain separate; retained RuntimeDirectoryPreserve=yes is not full login-lifetime
compliance. QA fixtures/development trust remain. Physical ARM64/current ThinkPad
and production M14 release pending; USB unchanged. No new Wine/translation,
macOS, mobile or physical suspend qualification. See docs/M14.3-results.txt and
HD2 releases/M14.3 for bounded scope, measured footprint and source/evidence.
'''
for name in ['AGENTS.md','docs/milestones.md']:
 p=Path(name);s=p.read_text();assert 'M14.3 bounded service-account runtime isolation is verified' not in s;p.write_text(s+text)
p=Path('README.md');p.write_text(p.read_text()+'''\n\n## M14.3 private desktop runtimes\n\nTen QEMU workflows passed across x86-64 and ARM64: private runtime permissions,\nSettings/file-grant GUI, restart/recovery, signed updates and fallback.\nNo new idle daemon; inherited production native binaries remain unchanged.\n[Verified report](docs/M14.3-results.txt). Physical ARM64 and production release\nremain pending; USB unchanged.\n''')
p=Path('docs/M14-release-review.txt');s=p.read_text();s=s.replace('soaks and representative workloads; inherited session runtime permissions and UI\nlayout refinements.','soaks and representative workloads; full login-session runtime lifecycle and UI\nlayout refinements.');s+='''\nM14.3 closes the bounded service-account runtime-mode/endpoint-isolation gate\nin QEMU with actual GUI/restart/refusal and signed migration checks. Session and\nSettings runtime folders are private0700, with only the display socket bound into\nSettings. This does not certify same-UID isolation, session/a11y bus separation\nor full login-session lifecycle (RuntimeDirectoryPreserve=yes remains). See\nM14.3-results.txt. The inherited compositor teardown diagnostic remains tracked
separately (known-diagnostics.json); successful restart recovery is not a fix for
that warning. Overall production M14 release review stays open.\n''';p.write_text(s)
p=Path('docs/M14.3-reproduction.txt');s=p.read_text().replace('M14.3 reproduction — candidate only until verified-results.json is accepted','M14.3 reproduction — accepted bounded QEMU profile').replace('all R2\noutput/evidence and SDK source names','all R2/R3\noutput/evidence and SDK source names').replace('Retain the rejected R1 probe-size preflight separately.','Retain rejected R1 probe-size and R2 focus-controller preflights separately.');s=s.replace('scripts/qualify-m143-r2-queue.py','scripts/qualify-m143-r3-queue.py').replace('scripts/audit-m143-r2-queue.sh','scripts/audit-m143-r3-queue.sh').replace('scripts/readback-m143-r2.py','scripts/readback-m143-r3.py').replace('scripts/finish-m143-compiler-after-audits.sh','scripts/finish-m143-r3-compiler-after-audits.sh');s+='''\nAccepted R3 uses byte-identical R2 payloads on fresh cloned paths, verified by\nfull old-to-new SHA256 comparison after two R3 reads. Build the cleaned Rust\nhelper via scripts/build-m143-r3-probe.sh (warnings denied); both rebuilt bytes\nmatch R2 before transfer. R3 controller removes the redundant Alt+Tab after the\npicker closes and restores Settings focus. Stage/normal OS bytes do not change.\nDo not count the incomplete R2 run as a resource or recovery qualification.\n''';p.write_text(s)
