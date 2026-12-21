Optional ZunoOS Wine ARM64 correction — Wine 10.0~repack-6

Upstream PAC fix: a83427f29e925d8b29cf58a55406d28bd95750a2
Upstream BTI fix: 64c22e090351fd37c6b4f38ce5235d4c9c1bdaa2
See evidence/m11/wine-arm-upstream-fixes.json for original URLs and SHA-256.
Debian source inputs and their SHA-256 are recorded separately; keep the complete
original and Debian source archives with these patches and the build recipe.

The PE ntdll.dll and Unix ntdll.so must both be rebuilt. Preserve ARM64 branch
protection. Use Debian's installed bindir/libdir/datarootdir; upstream defaults
look for NLS data in the wrong directory and are not a valid replacement here.

Debian's temporary-directory and version-header patches assume an in-tree build.
For an out-of-tree build, link include/wine/server_tmpdir.h to the patched source
header, generate dlls/ntdll/unix/version.h with the same VENDOR string, and make
that generated header visible beside the Unix source. These are build-layout
workarounds, not fabricated header contents or changes to Wine behavior.

A small optional Debian package diverts and preserves the original two files.
Original LGPL source, patches, compiler flags, generated version string and
package scripts must accompany redistribution. No production support, general
Windows compatibility, translation or physical ARM64 certification is implied.
