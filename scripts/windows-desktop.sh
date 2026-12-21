#!/bin/sh
# Curated optional Windows application, always as dedicated unprivileged UID.
set -eu
[ "$(id -u)" = 992 ] || exit 64
state=/var/lib/zuno-windows
if [ "$(uname -m)" = aarch64 ]; then
  [ -f /run/zuno-fex/ready ] || exit 69
  [ "$1" != install ] || exit 64
  state=/state/zuno-windows
  export HOME="$state" FEX_ROOTFS=/run/fex/root FEX_DISABLEL2CACHE=1 FEX_DYNAMICL1CACHE=1
  export PATH=/run/fex/bin:/usr/bin:/bin WINEDEBUG=fixme-all
  winrun() { limit="$1"; shift; timeout "$limit" FEX /usr/lib/wine/wine64 "$@"; }
  server_wait() { timeout 45 FEX /usr/lib/wine/wineserver64 -w; }
else
  winrun() { limit="$1"; shift; timeout "$limit" /usr/lib/wine/wine64 "$@"; }
  server_wait() { /usr/lib/wine/wineserver64 -w; }
fi
export WINEPREFIX="$state/prefix" WINEARCH=win64
export WAYLAND_DISPLAY=/run/zuno/wayland-0 XDG_RUNTIME_DIR=/run/zuno-windows
export WINEDLLOVERRIDES='mscoree,mshtml,winemenubuilder.exe=d'
[ ! -S /run/zuno-windows/wayland-0 ] || export WAYLAND_DISPLAY=/run/zuno-windows/wayland-0
unset DISPLAY
case "${1:-}" in
 install|guided)
  if [ "$1" = guided ]; then
    payload="$XDG_RUNTIME_DIR/verified-installer.exe"
    dd if=/run/zuno-7zip-inbox/installer.exe of="$payload" iflag=nofollow,nonblock bs=65536 count=26 status=none
    printf '%s  %s\n' '9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec' "$payload" | sha256sum -c -
  else
    payload=/usr/share/zunoos/windows/7z2606-x64.exe
  fi
  if [ ! -f "$WINEPREFIX/.zuno-wine-ready" ]; then
    system32="$WINEPREFIX/drive_c/windows/system32"
    mkdir -p "$system32"
    # Debian provides this PE dependency separately from Wine's generated prefix.
    dll=/usr/x86_64-w64-mingw32/lib/zlib1.dll
    [ -f "$dll" ] || dll=/usr/lib/x86_64-linux-gnu/wine/x86_64-windows/zlib1.dll
    cp "$dll" "$system32/zlib1.dll"
    winrun 180 wineboot.exe --init
    if [ "$state" = /var/lib/zuno-windows ]; then /usr/lib/wine/wineserver64 -k; fi
    server_wait
    if [ "$state" = /state/zuno-windows ]; then sh /run/zuno-fex/compact.sh; fi
    touch "$WINEPREFIX/.zuno-wine-ready"
  fi
  rm -f "$WINEPREFIX/dosdevices/z:"
  mkdir -p "$WINEPREFIX/drive_c/work" "$WINEPREFIX/drive_c/install"
  cp "$payload" "$WINEPREFIX/drive_c/install/7z2606-x64.exe"
  [ -e "$WINEPREFIX/drive_c/work/welcome.txt" ] || printf 'ZunoOS Windows workspace\r\n' > "$WINEPREFIX/drive_c/work/welcome.txt"
  winrun 90 'C:\install\7z2606-x64.exe' /S '/D=C:\7-Zip'
  [ -f "$WINEPREFIX/drive_c/7-Zip/7zFM.exe" ]
  server_wait
  if [ "$state" = /state/zuno-windows ]; then
    echo "a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931  $WINEPREFIX/drive_c/7-Zip/7zFM.exe" | sha256sum -c -
    unlink "$WINEPREFIX/drive_c/install/7z2606-x64.exe"
  fi
  touch "$state/.installed"
  printf 'ZUNO_WINDOWS INSTALLED\n' ;;
 launch)
  [ -f "$WINEPREFIX/drive_c/7-Zip/7zFM.exe" ] || { echo 'Install 7-Zip first';exit 1; }
  rm -f "$WINEPREFIX/dosdevices/z:"
  printf 'ZUNO_WINDOWS LAUNCH\n'
  winrun 0 'C:\7-Zip\7zFM.exe' 'C:\work\'
  server_wait ;;
 uninstall|remove-keep|remove-delete)
  if [ -f "$WINEPREFIX/drive_c/7-Zip/7zFM.exe" ]; then
  [ -f "$WINEPREFIX/drive_c/7-Zip/Uninstall.exe" ] || exit 1
  winrun 90 'C:\7-Zip\Uninstall.exe' /S
  server_wait
  [ ! -f "$WINEPREFIX/drive_c/7-Zip/7zFM.exe" ]
  fi
  if [ "$1" = remove-delete ]; then
    rm -rf -- "$WINEPREFIX/drive_c/work"
    test ! -e "$WINEPREFIX/drive_c/work"
  fi
  rm -f "$state/.installed"
  printf 'ZUNO_WINDOWS REMOVED %s\n' "$1" ;;
 *) exit 64 ;;
esac
