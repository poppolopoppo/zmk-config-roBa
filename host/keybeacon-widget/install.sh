#!/usr/bin/env bash
# Install the KeyBeacon daemon (user service) and the Plasma widget.
set -euo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DATA="$HOME/.local/share/keybeacon"
VENV="$DATA/venv"
UNIT_DIR="$HOME/.config/systemd/user"

echo "==> Python venv: $VENV"
python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet "$HERE/daemon"

echo "==> systemd user unit"
install -Dm644 "$HERE/systemd/keybeacon-daemon.service" "$UNIT_DIR/keybeacon-daemon.service"
systemctl --user daemon-reload
systemctl --user enable keybeacon-daemon.service
systemctl --user restart keybeacon-daemon.service

bash "$HERE/install-widgets.sh"

cat <<'EOF'

Done. Next steps:
  1. Flash the right (central) half with the KeyBeacon firmware.
  2. Right-click your panel -> Add Widgets -> "KeyBeacon".
  3. Watch the daemon: journalctl --user -u keybeacon-daemon -f
     Probe the link:  ~/.local/share/keybeacon/venv/bin/keybeacon-daemon --probe
EOF
