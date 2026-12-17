#!/usr/bin/env bash
# Remove the KeyBeacon daemon, its user unit and the RoBa Plasma widgets.
set -euo pipefail

systemctl --user disable --now keybeacon-daemon.service 2>/dev/null || true
rm -f "$HOME/.config/systemd/user/keybeacon-daemon.service"
systemctl --user daemon-reload
for id in org.bek.keybeacon org.bek.eeprofile; do
    kpackagetool6 -t Plasma/Applet -r "$id" 2>/dev/null || true
done
plasma="${XDG_DATA_HOME:-$HOME/.local/share}/plasma"
if [[ ! -d "$plasma/plasmoids/org.bek.eeprofile" && ! -d "$plasma/plasmoids/org.bek.keybeacon" ]]; then
    rm -f "$plasma/org/bek/desktop/"{libbekdesktop.so,qmldir}
fi
rm -rf "$HOME/.local/share/keybeacon"

echo "KeyBeacon daemon and widgets removed."
