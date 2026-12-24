#!/bin/bash
# Publish a ZunoOS build on GitHub. Only the owner runs this, on their own Mac.
#
#   scripts/publish-release.sh BUILD_DIR
#
# From a finished build (scripts/build-in-docker.sh amd64 VERSION) it makes, in
# BUILD_DIR/release/:
#   zunoos-VERSION-ARCH-usb.img.xz      the USB image testers write to a stick
#   zunoos-VERSION-ARCH.raucb           the signed update (asks for the signing passphrase)
#   ... and a .sha256 file for each
# then shows them and, after you confirm, publishes them as a GitHub release
# with `gh` (a pre-release for -dev, -beta and -rc versions).
set -euo pipefail
die() { echo "STOPPED: $*" >&2; exit 1; }
repo=$(cd "$(dirname "$0")/.." && pwd -P)
b=$(cd "${1:?usage: scripts/publish-release.sh BUILD_DIR}" && pwd -P)
for f in usb.img root.sqfs SHA256SUMS; do [ -s "$b/$f" ] || die "$b/$f is missing"; done
(cd "$b" && shasum -a 256 -c SHA256SUMS >/dev/null) || die "the build's files do not match SHA256SUMS"
# Version and architecture, from the folder name: 1.4.0-beta.1-amd64-20261224-030301
name=$(basename "$b")
version=$(sed -E 's/^([0-9]+\.[0-9]+\.[0-9]+(-(dev|beta|rc)\.[0-9]+)?)-(amd64|arm64)-.*/\1/' <<<"$name")
arch=$(sed -E 's/^.*-(amd64|arm64)-[0-9]{8}-[0-9]{6}$/\1/' <<<"$name")
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-(dev|beta|rc)\.[0-9]+)?$ ]] && [[ $arch =~ ^(amd64|arm64)$ ]] ||
  die "cannot read the version and architecture from the folder name $name"
command -v gh >/dev/null || die "the GitHub command gh is needed (brew install gh, then gh auth login)"
# The release is tagged on GitHub's compact branch, so publish the code first.
git -C "$repo" fetch -q origin compact 2>/dev/null || true
[ "$(git -C "$repo" rev-parse HEAD)" = "$(git -C "$repo" rev-parse origin/compact 2>/dev/null)" ] ||
  die "this copy has changes that are not on GitHub yet. Run: git push origin compact"
remote=$(git -C "$repo" remote get-url origin 2>/dev/null | sed -E 's#(https://github.com/|git@github.com:)##; s#\.git$##')
want=$(. "$repo/config/build.env"; echo "${ZUNO_UPDATE_REPO:-}")
[ -n "$want" ] && [ "$remote" = "$want" ] || die "origin ($remote) is not the update repository in config/build.env ($want)"

out=$b/release; mkdir -p "$out"
usb=zunoos-$version-$arch-usb.img.xz
if [ ! -s "$out/$usb" ]; then
  echo "== Compressing the USB image (a few minutes)"
  xz -T0 -6 -c "$b/usb.img" > "$out/$usb.part" && mv "$out/$usb.part" "$out/$usb"
fi
(cd "$out" && shasum -a 256 "$usb" > "$usb.sha256")

echo "== Signing the update"
"$repo/scripts/update-signing.sh" bundle "$b"
for f in "zunoos-$version-$arch.raucb" "zunoos-$version-$arch.raucb.sha256"; do
  [ -s "$b/$f" ] || die "$f was not made"
  cp "$b/$f" "$out/"
done

notes=$out/notes.md
kind="x86-64 PCs"; [ "$arch" = arm64 ] && kind="ARM64 computers"   # (no case inside $(...): macOS bash 3.2)
grep -qs "^ZunoOS $version for $kind" "$notes" || cat > "$notes" <<N
ZunoOS $version for $kind.

**New here?** Follow the [tester guide](https://github.com/$want/blob/compact/docs/Beta-Tester-Guide.md):
download \`$usb\` and write it to a USB stick with balenaEtcher or Rufus.

**Already running ZunoOS?** Settings → Software Update installs this version.

Report problems at https://github.com/$want/issues/new/choose
N
pre=""; [[ $version == *-* ]] && pre=--prerelease
echo
echo "Release v$version on $want$([ -n "$pre" ] && echo " (pre-release)"):"
ls -lh "$out" | sed 1d
echo "Notes: $notes (edit it now if you like)"
read -r -p "Publish? Type yes: " ok
[ "$ok" = yes ] || { echo "Not published. The files stay in $out."; exit 0; }
gh release create "v$version" $pre --repo "$want" --title "ZunoOS $version" --notes-file "$notes" \
  "$out/$usb" "$out/$usb.sha256" "$out/zunoos-$version-$arch.raucb" "$out/zunoos-$version-$arch.raucb.sha256"
echo "Published: https://github.com/$want/releases/tag/v$version"
