#!/bin/bash
# Build ZunoOS on a Mac with Docker Desktop, then boot it in QEMU.
#
#   scripts/build-in-docker.sh [arm64|amd64] [VERSION]      build, then boot
#   scripts/build-in-docker.sh boot arm64|amd64 BUILD_DIR   boot an earlier build
#
# The default is arm64, which is native on Apple Silicon. Building amd64 there
# is emulated and much slower.
#
# The image goes to build/ (on Macintosh HD2), or to ZUNO_OUT if it is set.
# The build log, VM log and screenshots go to evidence/vm-<time>-<arch>/.
#
# The build container is privileged, because the build mounts /proc, /sys and
# /dev inside the new system. It sees the repository read-only and can write
# only to the new build and evidence folders.
set -euo pipefail
usage() { sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 64; }
die() { echo "STOPPED: $*" >&2; exit 1; }

mode=build
if [ "${1:-}" = boot ]; then mode=boot; shift; fi
arch=${1:-arm64}
case "$arch" in arm64|amd64) ;; *) usage ;; esac
repo=$(cd "$(dirname "$0")/.." && pwd -P)
stamp=$(date +%Y%m%d-%H%M%S)
report=$repo/evidence/vm-$stamp-$arch
case "$(uname -m)" in arm64|aarch64) host=arm64 ;; *) host=amd64 ;; esac

native_qemu() {  # can this Mac run the image at full speed?
  [ "$(uname -s)" = Darwin ] && [ "$arch" = "$host" ] && command -v python3 >/dev/null || return 1
  case "$arch" in arm64) command -v qemu-system-aarch64 ;; amd64) command -v qemu-system-x86_64 ;; esac >/dev/null
}
need_docker() {
  command -v docker >/dev/null || die "the docker command was not found. Open Docker Desktop once, then try again."
  docker info >/dev/null 2>&1 || die "Docker is not running. Open Docker Desktop, wait until it says it is running, then try again."
}
tools_image() {  # tools_image ARCH: Debian 13 with the build and VM tools
  docker build --platform "linux/$1" -t "zunoos-tools:$1" - <<'D'
FROM debian:trixie
RUN apt-get update && apt-get install -y --no-install-recommends \
      mmdebstrap squashfs-tools e2fsprogs ca-certificates passwd python3 dosfstools mtools fdisk \
      qemu-system-arm qemu-system-x86 ipxe-qemu \
    && rm -rf /var/lib/apt/lists/*
# mmdebstrap's apt hooks write to file descriptors above 9 ("cat >&16"), which
# dash cannot; with an emulated x86-64 container they always are. bash can.
RUN ln -sf bash /bin/sh
D
}

if [ "$mode" = boot ]; then
  build=$(cd "${2:?build directory}" && pwd -P)
else
  version=${2:-1.4.0-dev.1}
  base=${ZUNO_OUT:-$repo/build}
  [ -d "$base" ] || die "$base is not available. Connect Macintosh HD2, or set ZUNO_OUT to another folder."
  base=$(cd "$base" && pwd -P)
  free=$(df -Pk "$base" | awk 'NR==2 {print int($4 / 1048576)}')
  [ "$free" -ge 10 ] || die "$base has $free GB free; the build needs 10 GB."
  need_docker
  build=$base/$version-$arch-$stamp
  mkdir -p "$build" "$report"
  echo "== Preparing the build tools"
  tools_image "$arch"
  # Prove that Docker can write to both folders before the long build starts.
  docker run --rm --platform "linux/$arch" -v "$build:/out" -v "$report:/report" "zunoos-tools:$arch" \
    sh -c 'touch /out/.probe /report/.probe && rm /out/.probe /report/.probe' ||
    die "Docker cannot write to $build. Allow that drive in Docker Desktop: Settings, Resources, File sharing."
  echo "== Building ZunoOS $version for $arch"
  docker run --rm --privileged --platform "linux/$arch" \
    -v "$repo:/repo:ro" -v "$build:/out" "zunoos-tools:$arch" \
    bash -c 'set -e; /repo/scripts/build-image.sh "$1" /var/tmp/image "$2"; cp /var/tmp/image/* /out/; cd /out; sha256sum -c SHA256SUMS' \
    build "$arch" "$version" 2>&1 | tee "$report/build.log"
fi
for f in vmlinuz initrd.img live.img; do [ -s "$build/$f" ] || die "$build/$f is missing"; done
mkdir -p "$report"

echo "== Booting the live system"
if native_qemu; then
  if [ "$(uname -s)" = Darwin ] && [ -z "${ZUNO_HEADLESS:-}" ]; then export SHOW=cocoa; fi
  ACCEL=hvf bash "$repo/tests/vm/boot-live.sh" "$arch" "$build" "$report" 120
else
  echo "No matching QEMU on this Mac, so this runs in Docker without acceleration (about 10 minutes)."
  need_docker
  tools_image "$host"
  docker run --rm --platform "linux/$host" -v "$repo:/repo:ro" -v "$build:/image:ro" -v "$report:/report" \
    "zunoos-tools:$host" bash /repo/tests/vm/boot-live.sh "$arch" /image /report 600
fi
echo
echo "Image:   $build"
echo "Results: $report"
