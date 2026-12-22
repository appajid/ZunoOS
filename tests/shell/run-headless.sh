#!/bin/sh
# Run the ZunoOS session in a headless labwc and take screenshots.
# Development only: on hosts without LayerShellQt the panels are normal
# windows, so this adds window rules that place them.
# Usage: ZUNO_RUN="commands" run-headless.sh SHELL_BUILD_DIR OUT_DIR
set -eu
build=$(realpath "$1"); out=$(realpath -m "$2"); shift 2
src=$(cd "$(dirname "$0")/../.." && pwd)
W=${ZUNO_W:-1280} H=${ZUNO_H:-800}
home=$(mktemp -d); export HOME=$home XDG_CONFIG_HOME=$home/.config XDG_DATA_HOME=$home/.local/share
export XDG_RUNTIME_DIR=$home/run; mkdir -p "$XDG_RUNTIME_DIR" "$out"; chmod 700 "$XDG_RUNTIME_DIR"
mkdir -p "$XDG_CONFIG_HOME/labwc" "$XDG_DATA_HOME/themes" "$home/bin" "$home/Pictures" "$XDG_CONFIG_HOME/zunoos"
# As on ZunoOS, the session's labwc files are the system copy (XDG_CONFIG_DIRS);
# Settings builds the user's copy from it.
mkdir -p "$home/xdg/labwc"; export XDG_CONFIG_DIRS=$home/xdg
cp "$src"/config/labwc/* "$home/xdg/labwc/"
cp -r "$src/config/theme/ZunoOS" "$src/config/theme/ZunoOS-Dark" "$XDG_DATA_HOME/themes/"
cp "$build"/zuno-menubar "$build"/zuno-dock "$build"/zuno-spotlight "$build"/zuno-notify "$build"/zuno-settings "$build"/zuno-installer "$build"/zuno-greeter "$src"/installer/zuno-install-disk "$src"/config/session/zuno-* "$home/bin/"
echo "${ZUNO_WALLPAPER:-$src/../wallpaper.jpg}" > "$XDG_CONFIG_HOME/zunoos/wallpaper"
cp "$src/shell/dock/dock.conf" "$XDG_CONFIG_HOME/zunoos/dock.conf"
# The Setup Assistant opens only when a test asks for it.
[ -n "${ZUNO_SETUP:-}" ] || touch "$XDG_CONFIG_HOME/zunoos/setup-done"
mkdir -p "$XDG_DATA_HOME/applications"; cp "$src/shell/spotlight/zuno-spotlight.desktop" "$XDG_DATA_HOME/applications/"
# Show only ZunoOS's apps, not everything installed on the development host.
mkdir -p "$home/sys/applications"
for id in ${ZUNO_APPS:-pcmanfm-qt qterminal featherpad}; do
  [ -f /usr/share/applications/$id.desktop ] && ln -s /usr/share/applications/$id.desktop "$home/sys/applications/"
done
for d in icons themes mime fonts X11; do ln -s /usr/share/$d "$home/sys/$d"; done
mkdir -p "$home/sys/zunoos"; ln -s "$src/assets/wallpapers/library-v1" "$home/sys/zunoos/wallpapers"
cp "$src/shell/settings/zuno-settings.desktop" "$XDG_DATA_HOME/applications/" 2>/dev/null || { mkdir -p "$XDG_DATA_HOME/applications"; cp "$src/shell/settings/zuno-settings.desktop" "$XDG_DATA_HOME/applications/"; }
mkdir -p "$XDG_DATA_HOME/icons"; python3 "$src/assets/icons/make_icons.py" "$XDG_DATA_HOME/icons/ZunoOS" >/dev/null
sh "$src/config/apps/apply.sh" "$home/sys/applications" "$XDG_DATA_HOME/applications"
export XDG_DATA_DIRS=$home/sys

export PATH=$home/bin:$PATH
# Development fallback placement: reserve space and pin the two panels.
dockh=128; reserved=70
sed -i "s|</core>|</core><margin top=\"28\" bottom=\"$reserved\" />\
<windowRules>\
<windowRule identifier=\"zuno-menubar\" serverDecoration=\"no\" skipTaskbar=\"yes\" skipWindowSwitcher=\"yes\" fixedPosition=\"yes\" ignoreFocusRequest=\"yes\"><action name=\"MoveTo\" x=\"0\" y=\"0\" /></windowRule>\
<windowRule identifier=\"zuno-spotlight\" serverDecoration=\"no\" skipTaskbar=\"yes\" skipWindowSwitcher=\"yes\"><action name=\"MoveTo\" x=\"0\" y=\"0\" /></windowRule>\
<windowRule identifier=\"zuno-notify\" serverDecoration=\"no\" skipTaskbar=\"yes\" skipWindowSwitcher=\"yes\" ignoreFocusRequest=\"yes\"><action name=\"MoveTo\" x=\"$((W-368))\" y=\"30\" /></windowRule>\
<windowRule identifier=\"zuno-dock\" serverDecoration=\"no\" skipTaskbar=\"yes\" skipWindowSwitcher=\"yes\" fixedPosition=\"yes\" ignoreFocusRequest=\"yes\"><action name=\"MoveTo\" x=\"0\" y=\"$((H-dockh))\" /></windowRule>\
</windowRules>|" "$home/xdg/labwc/rc.xml"
sed -i '/lxqt-policykit-agent/d' "$home/xdg/labwc/autostart"
cat > "$home/inside.sh" <<IN
#!/bin/sh
sleep 3
wlr-randr --output HEADLESS-1 --custom-mode ${W}x${H} 2>/dev/null || true
OUT="$out" sh -c "\$ZUNO_RUN" &
sleep ${ZUNO_WAIT:-8}
grim "$out/desktop.png"
labwc --exit
IN
chmod +x "$home/inside.sh"
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_HEADLESS_OUTPUTS=1 WLR_LIBINPUT_NO_DEVICES=1
timeout 90 dbus-run-session -- labwc -s "$home/inside.sh" >"$out/labwc.log" 2>&1 || true
ls -l "$out"
rm -rf "$home"
