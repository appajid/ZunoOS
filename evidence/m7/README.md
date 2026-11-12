# M7 verified functional cohort with open PSS target

The pinned optional image tests 7-Zip 26.06 x64 through Wine 10.0~repack-6.
Production input commit is recorded in source-commit.txt. Build inputs and
installed scripts match; final5-build.log contains the read-only image audit.
M6 payloads and package versions are unchanged. Wine64 plus fonts-wine and
required dependencies add 33 packages, with no Xwayland or wine32.

The builder was off before the sequential suite. ordinary/ contains a full
native desktop workflow without M7 injection. run1 through run3 are separate
fresh-prefix snapshot boots, each with four RAM phases and seven scanouts.
The independent audit re-parses raw logs, checks provenance/pixel hashes and
independently validates the actual GUI-created ZIP contents and CRC. Negative
controls reject altered RAM and a corrupt PNG. runN-result.zip preserves the
actual archive; it is not a Linux-created substitute.

Vendor uninstall and profile reset are distinct operations. Uninstall preserves
user data and leaves the Wine prefix. The test then preserves user files outside
the prefix, explicitly resets it and measures again. Both cleanup phases have
zero remaining compatibility processes. No drop_caches is used.

The 128 MiB aggregate warm PSS target was NOT met: median 139.50 MiB. It remains
an open optimization item; this is functional verification with that resource
limitation, not acceptance of every original target. The original +32 MiB
after-uninstall goal also was not consistently met in pilots/runs. The revised
protocol retains that phase and applies the complete-cleanup growth gate after
explicit prefix reset, with both values published. Rejected pilots and protocol
amendments remain in m7-development/README.md and docs/M7-design.md.

Initialization emits Wine COM/RPC/SetupAPI and missing-32-bit-helper diagnostics.
Raw traces and per-run diagnostic lists retain them. Compatibility is limited to
the tested app/version, small ZIP workflow and x86-64 virtual devices. ARM64
Windows applications, real hardware and a general Windows launcher remain open.
