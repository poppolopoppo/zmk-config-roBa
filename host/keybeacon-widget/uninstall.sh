#!/usr/bin/env bash
# Remove the KeyBeacon daemon, its user unit and the Plasma widget.
set -euo pipefail

systemctl --user disable --now keybeacon-daemon.service 2>/dev/null || true
rm -f "$HOME/.config/systemd/user/keybeacon-daemon.service"
systemctl --user daemon-reload
kpackagetool6 -t Plasma/Applet -r org.bek.keybeacon 2>/dev/null || true
rm -rf "$HOME/.local/share/keybeacon"

echo "KeyBeacon daemon and widget removed."
