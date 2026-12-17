#!/usr/bin/env bash
# Remove the KeyBeacon daemon, its user unit and the Plasma widget.
set -euo pipefail

systemctl --user disable --now keybeacon-daemon.service 2>/dev/null || true
rm -f "$HOME/.config/systemd/user/keybeacon-daemon.service"
systemctl --user daemon-reload
kpackagetool6 -t Plasma/Applet -r org.bek.keybeacon 2>/dev/null || true
plasma="${XDG_DATA_HOME:-$HOME/.local/share}/plasma"
if [[ ! -d "$plasma/plasmoids/org.bek.eeprofile" && ! -d "$plasma/plasmoids/org.bek.keybeacon" ]]; then
    rm -f "$plasma/org/bek/desktop/"{libbekdesktop.so,qmldir}
fi
rm -rf "$HOME/.local/share/keybeacon"

echo "KeyBeacon daemon and widget removed."
