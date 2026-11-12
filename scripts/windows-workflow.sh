#!/bin/sh
# Test-only Windows workflow; invoked as dedicated nonroot service identity.
set -eu
export WINEPREFIX=/var/lib/zuno-windows/prefix WINEARCH=win64
export WAYLAND_DISPLAY=/run/zuno/wayland-0 XDG_RUNTIME_DIR=/run/zuno-windows
export WINEDLLOVERRIDES='mscoree,mshtml,winemenubuilder.exe=d'
unset DISPLAY
wine=/usr/lib/wine/wine64
fail(){ printf 'M7_ERROR worker-%s\n' "$1";exit 1; }
mark(){ printf '%s uptime=%s\n' "$1" "$(cut -d ' ' -f 1 /proc/uptime)"; }
gate(){ n=0;until [ -f "/run/zuno-windows/$1" ];do n=$((n+1));[ "$n" -lt 1200 ] || fail "gate-$1";sleep .1;done; }
[ "$(id -u)" = 992 ] || fail identity
[ ! -e "$WINEPREFIX" ] || fail prefix-not-fresh
mark M7_PREFIX_BEGIN
timeout 180 "$wine" wineboot.exe --init
# This file-archiver profile does not expose guest USB or HID devices.
for driver in winebus wineusb;do
 "$wine" reg.exe add 'HKLM\System\CurrentControlSet\Services\'"$driver" /v Start /t REG_DWORD /d 4 /f
done
printf 'M7_DEVICE_PROFILE usb_hid=disabled\n'
# Finish the initialization session before starting the installed application.
/usr/lib/wine/wineserver64 -k
/usr/lib/wine/wineserver64 -w
mark M7_PREFIX_READY
mkdir -p "$WINEPREFIX/drive_c/install" "$WINEPREFIX/drive_c/work"
cp /usr/share/zunoos/windows/7z2606-x64.exe "$WINEPREFIX/drive_c/install/"
rm -f "$WINEPREFIX/dosdevices/z:"
printf 'ZunoOS M7 Windows archive round trip\r\nUTF-8: café\r\n' > "$WINEPREFIX/drive_c/work/sample.txt"
[ ! -r /var/lib/zuno-documents/welcome.txt ] || fail native-documents-readable
[ ! -r /var/lib/zuno-app/state ] || fail native-state-readable
cd "$WINEPREFIX/drive_c/work"
printf 'M7_ISOLATION uid=992 z_drive=absent native_documents=denied native_state=denied\n'
mark M7_INSTALL_BEGIN
timeout 90 "$wine" 'C:\install\7z2606-x64.exe' /S '/D=C:\7-Zip'
[ -f "$WINEPREFIX/drive_c/7-Zip/7zFM.exe" ] || fail install-files
"$wine" 'C:\7-Zip\7z.exe' i
"$wine" reg.exe query 'HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\7-Zip'
# Saved window preference uses the vendor's documented source representation:
# four RECT int32 values followed by a uint32 maximized flag.
"$wine" reg.exe add 'HKCU\Software\7-Zip\FM' /v Position /t REG_BINARY /d 000000000000000020030000a802000001000000 /f
mark M7_INSTALLED
"$wine" 'C:\7-Zip\7zFM.exe' 'C:\work\' &
gui=$!;mark M7_GUI_LAUNCH
wait "$gui" || fail first-gui-exit
[ -s "$WINEPREFIX/drive_c/work/result.zip" ] || fail gui-save
mark M7_SAVED
"$wine" 'C:\7-Zip\7z.exe' t 'C:\work\result.zip'
"$wine" 'C:\7-Zip\7z.exe' x 'C:\work\result.zip' '-oC:\extracted' -y
cmp "$WINEPREFIX/drive_c/work/sample.txt" "$WINEPREFIX/drive_c/extracted/sample.txt" || fail roundtrip
printf 'M7_ROUNDTRIP_OK\n'
"$wine" 'C:\7-Zip\7zFM.exe' 'C:\work\result.zip' &
gui=$!;mark M7_REOPEN_LAUNCH
wait "$gui" || fail reopened-gui-exit
mark M7_REOPEN_CLOSED
gate uninstall
mark M7_UNINSTALL_BEGIN
timeout 90 "$wine" 'C:\7-Zip\Uninstall.exe' /S
n=0;while [ -e "$WINEPREFIX/drive_c/7-Zip/7zFM.exe" ];do n=$((n+1));[ "$n" -lt 200 ] || fail uninstall-files;sleep .1;done
if "$wine" reg.exe query 'HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\7-Zip';then fail registry-remains;fi
printf 'M7_UNINSTALL_REGISTRY_ABSENT\n'
if timeout 20 "$wine" 'C:\7-Zip\7zFM.exe';then fail removed-app-launched;fi
printf 'M7_REMOVED_APP_LAUNCH_DENIED\n'
/usr/lib/wine/wineserver64 -k
/usr/lib/wine/wineserver64 -w
[ -s "$WINEPREFIX/drive_c/work/result.zip" ] && [ -s "$WINEPREFIX/drive_c/work/sample.txt" ] || fail user-data-lost
mark M7_UNINSTALLED
