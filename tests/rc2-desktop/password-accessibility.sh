#!/bin/sh
# Run as the session's trusted accessibility consumer on the greeter.
set -eu
bus() { busctl --timeout=4 --address=unix:path=/run/zuno-a11y/bus -- "$@"; }
children() {
    rows=$(bus call "$1" "$2" org.a11y.atspi.Accessible GetChildren)
    printf '%s\n' "$rows" | grep -oE '"[^"]+"' | tr -d '"' | paste - -
}
registry=org.a11y.atspi.Registry
root=/org/a11y/atspi/accessible/root
children "$registry" "$root" | while read -r app tree; do
    children "$app" "$tree" | while read -r host window; do
        children "$host" "$window" | while read -r owner control; do
            name=$(bus get-property "$owner" "$control" org.a11y.atspi.Accessible Name)
            if [ "$name" = 's "Session password"' ]; then
                role=$(bus call "$owner" "$control" org.a11y.atspi.Accessible GetRoleName)
                [ "$role" = 's "password text"' ] || exit 1
                [ "$(bus get-property "$owner" "$control" org.a11y.atspi.Text CharacterCount)" = 'i 0' ] || exit 1
                [ "$(bus call "$owner" "$control" org.a11y.atspi.Text GetText ii 0 -1)" = 's ""' ] || exit 1
                printf 'RC2_PASSWORD_VALUE_AND_LENGTH_CONCEALED\n'
            fi
        done
    done
done | grep -Fx RC2_PASSWORD_VALUE_AND_LENGTH_CONCEALED
