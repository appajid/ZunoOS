#!/bin/bash
set -euo pipefail
arch=$1
work=$(mktemp -d)
mount -t tmpfs -o size=2000M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{base,pack,upper,overlay,root}
src=/mnt/previous
if [ "$arch" = arm64 ]; then src=/mnt/arm-root; fi
app=mousepad
debian_app=mousepad
exe=usr/bin/mousepad
if [[ "$2" == native-xarchiver-* ]]; then
    app=xarchiver
    debian_app=xarchiver
    exe=usr/bin/xarchiver
    src=/mnt/previous/$arch
    case "$arch" in
        amd64) pin=e13a438af5879972bea27b7638b67c09f15f9daf8262d71f5d9462605e4da412 ;;
        arm64) pin=d0b62b178784e6464a4c1224c6640e29b744f7d1f716bed5803eaae6646055a5 ;;
    esac
    echo "$pin  $src/root.squashfs" | sha256sum -c -
elif [[ "$2" == native-geany-* ]]; then
    app=geany
    debian_app=geany
    exe=usr/bin/geany
    src=/mnt/previous/$arch
    case "$arch" in
        amd64) pin=e5bfa7109d94bfa40e1fecc4ef3a76594a8642e29fcb9475d59e636989e6530b ;;
        arm64) pin=3776e1c1af0723e358068de2c084f576e47207bef68556a9b9f51fc1a9763dee ;;
    esac
    echo "$pin  $src/root.squashfs" | sha256sum -c -
elif [[ "$2" == native-drawing-* ]]; then
    app=drawing
    debian_app=drawing
    exe=usr/bin/drawing
    src=/mnt/previous/$arch
    case "$arch" in
        amd64) pin=d2ad0179c32df0ef16e14c012e972bd93c73acea0133d6645abccebb58738cc8 ;;
        arm64) pin=d69c7cb55d69896af387cf9d6a0e6d92ef004fdb7301ddd9ca58414d1cbf266b ;;
    esac
    echo "$pin  $src/root.squashfs" | sha256sum -c -
elif [[ "$2" == native-abiword-* ]]; then
    app=abiword
    debian_app=abiword
    exe=usr/bin/abiword
    src=/mnt/previous/$arch
    case "$arch" in
        amd64) pin=92d826a86b7081710f185f72defbcd5cd6258e5148519542602d372a7b534cfe ;;
        arm64) pin=531d166e1f294f72d5f6230acbe469c47694d3c269b41043156a510814a41dcc ;;
    esac
    echo "$pin  $src/root.squashfs" | sha256sum -c -
elif [[ "$2" == native-gnumeric-* ]]; then
    app=gnumeric
    debian_app=gnumeric
    exe=usr/bin/gnumeric
    src=/mnt/previous/$arch
    case "$arch" in
        amd64) pin=289d78e1bbe5be0f0eb9c069d4c12a986edf73098d821b4876d8bcb0d0e233ad ;;
        arm64) pin=25fdf6892f96209d61575d171e26f5b454745432096da35cb511b74bd7a9c567 ;;
    esac
    echo "$pin  $src/root.squashfs" | sha256sum -c -
elif [[ "$2" == native-net-* ]]; then
    app=net
    debian_app=sgt-puzzles
    exe=usr/games/sgt-net
    src=/mnt/previous/$arch
    case "$arch" in
        amd64) pin=860cc244fc348b951b588a410a8a5348e70279f278c1cc89244769850aa39787 ;;
        arm64) pin=1863e8989dfd909beb54d8240528a08aef2d24f93a9e55bc6d147d6d9fcafbef ;;
    esac
    echo "$pin  $src/root.squashfs" | sha256sum -c -
else
    (cd "$src" && sha256sum -c root.sha256)
fi
mount -o loop,ro "$src/root.squashfs" "$work/base"
out=/alpha/$arch
mkdir -p "$out"
sdk=/var/tmp/zuno-compiler.m4-$arch
repo=/mnt/zuno
if [[ "$2" == *-pack ]]; then
    modprobe virtio_net
    dev=$(ls /sys/class/net | grep -v '^lo$' | head -1)
    ip link set "$dev" up
    ip addr replace 10.0.2.15/24 dev "$dev"
    ip route replace default via 10.0.2.2
    rm -f "$sdk/etc/resolv.conf"
    printf 'nameserver 10.0.2.3\n' > "$sdk/etc/resolv.conf"
    job=/tmp/zuno-$app
    mkdir -p "$sdk$job/debs/partial"
    cp "$work/base/var/lib/dpkg/status" "$sdk$job/status"
    chroot "$sdk" apt-get -o Acquire::Retries=2 -o Acquire::http::Timeout=20 update --error-on=any
    packages=("$debian_app")
    if [[ "$app" == xarchiver ]]; then packages+=(zip unzip); fi
    if [[ "$app" == drawing ]]; then packages+=(librsvg2-common); fi
    chroot "$sdk" apt-get -y --no-install-recommends --download-only -o Dir::State::status="$job/status" -o Dir::Cache::archives="$job/debs" install "${packages[@]}"
    for deb in "$sdk$job/debs/"*.deb; do
        dpkg-deb -f "$deb" Package Version Architecture | tr '\n' ' '
        sha256sum "$deb" | cut -d' ' -f1
        if [[ "$app" == net && "$(dpkg-deb -f "$deb" Package)" == sgt-puzzles ]]; then
            # Ship a single game with its own desktop assets, manual and Debian copyright.
            dpkg-deb --fsys-tarfile "$deb" | tar -xf - -C "$work/pack" --wildcards './usr/games/sgt-net' './usr/share/applications/sgt-net.desktop' './usr/share/icons/*/*/apps/sgt-net.png' './usr/share/doc/sgt-puzzles/*' './usr/share/man/man6/sgt-net.6.gz'
        else
            dpkg-deb -x "$deb" "$work/pack"
        fi
    done > "$out/debian-packages.txt"
    pack="$work/pack"
    if [[ "$app" == drawing ]]; then
        # Debian normally registers SVG support in a package trigger. Build the
        # cache against precisely the loaders visible in the app's private /usr.
        triplet=$(chroot "$sdk" dpkg-architecture -qDEB_HOST_MULTIARCH)
        pixbuf=/usr/lib/$triplet/gdk-pixbuf-2.0
        mkdir -p "$work/merged" "$pack$pixbuf/2.10.0"
        mount -t overlay overlay -o "lowerdir=$pack:$work/base" "$work/merged"
        chroot "$work/merged" "$pixbuf/gdk-pixbuf-query-loaders" > "$work/loaders.cache"
        grep -q libpixbufloader_svg.so "$work/loaders.cache"
        umount "$work/merged"
        cp "$work/loaders.cache" "$pack$pixbuf/2.10.0/loaders.cache"
    fi
    # Merge schemas with the base since GSettings reads a single compiled cache per directory.
    mkdir -p "$pack/usr/share/glib-2.0/schemas"
    cp -n "$work/base"/usr/share/glib-2.0/schemas/*.xml "$pack/usr/share/glib-2.0/schemas/" 2>/dev/null || :
    if [ ! -x "$sdk/usr/bin/glib-compile-schemas" ]; then
        chroot "$sdk" apt-get -y --no-install-recommends install libglib2.0-bin
    fi
    mkdir -p "$sdk$job/schemas"
    cp -a "$pack/usr/share/glib-2.0/schemas/." "$sdk$job/schemas/"
    chroot "$sdk" glib-compile-schemas --strict "$job/schemas"
    cp "$sdk$job/schemas/gschemas.compiled" "$pack/usr/share/glib-2.0/schemas/"

    mkdir -p "$pack/usr/lib/extension-release.d"
    printf 'ID=zunoos\nVERSION_ID=0.1.0\n' > "$pack/usr/lib/extension-release.d/extension-release.$app"
    test -x "$pack/$exe"
    mksquashfs "$pack" "$out/$app.squashfs" -comp zstd -noappend -no-progress -processors 2
    (cd "$out" && sha256sum "$app.squashfs" > "$app.sha256.tmp" && mv "$app.sha256.tmp" "$app.sha256")
    echo "NATIVE_EDITOR_PACK_OK $arch"
    exit
fi
bash /mnt/zuno/scripts/build-native-editor-root.sh "$arch" "$work" "$out" "$sdk" "$app" "$src"
