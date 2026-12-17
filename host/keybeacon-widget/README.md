# KeyBeacon on RoBa (Linux/KDE)

Shows the RoBa keyboard's live state in a KDE Plasma 6 panel widget: active layer,
held modifiers, per-half battery, profile slot and whether this computer owns the
link. State arrives from the keyboard's [KeyBeacon](https://ykiewang.github.io/keybeacon/)
BLE service (KBP) through a small user-level daemon; nothing is polled.

The official KeyBeacon app is macOS/Windows only, so this repo ships its own
daemon + plasmoid for Linux.

## What you need

- Plasma 6.8 or newer, CMake 3.21+, a C++17 compiler, Qt 6.6+ (Qml, DBus)
  and KF6 Config development files.
- BlueZ running, keyboard paired and connected as a Bluetooth HID device.
- The `roBa_R` firmware from this repo, which enables the `zmk-keybeacon` module
  (`CONFIG_ZMK_KEYBEACON=y`, keymap characteristic disabled).

## Widget-only updates

Run `bash install-widgets.sh` here to update KeyBeacon without touching the daemon.
Add `--with-easyeffects` to also install Easy Effects Profile (requires EasyEffects
and your existing `~/.local/bin/ee-profile` helper). Restart Plasma after updating.
Keep the installed layout: both applets import the shared native plugin relative
to their `contents/ui` directory under `$XDG_DATA_HOME/plasma`.

KeyBeacon reads an initial snapshot on startup and service replacement, then
consumes D-Bus property changes. Easy Effects Profile watches the `[Presets]`
entries in `$XDG_CONFIG_HOME/easyeffects/db/easyeffectsrc` (default `~/.config`).
It displays the last saved profiles, including when EasyEffects is stopped.
Only button clicks launch the helper or EasyEffects.

## Firmware

The module is pinned in `config/west.yml` and enabled only on the right (central)
half in `boards/shields/roBa/roBa_R.conf`. Flash the right half first:

```bash
cp roBa_R/zephyr/zmk.uf2 /run/media/$USER/XIAO-SENSE/
```

Layer names come from the `label` properties in `config/roBa.keymap`
(`BASE`, `FUNCTION`, `NUM`, …). Without a label the widget falls back to `L<n>`.

## Deploy on another machine

The firmware lives on the keyboard, so another computer only needs the host
side. On each Linux/KDE machine where you want the panel:

1. **Requirements**: KDE Plasma 6.8 or newer, BlueZ, Python 3.11+,
   `kpackagetool6` and a running systemd user session. No root is needed.
2. **Get this repository** at the branch/tag you want (or copy just
   `host/keybeacon-widget/`).
3. **Pair the keyboard** with that computer over Bluetooth as a normal BLE HID
   (use one of the keyboard's profile slots). No firmware work is required.
4. **Install**:
   ```bash
   host/keybeacon-widget/install.sh
   ```
   This creates `~/.local/share/keybeacon/venv`, installs and starts the
   `keybeacon-daemon` user service, and installs the `org.bek.keybeacon` widget.
5. **Add the widget**: right-click the panel → **Add Widgets** → **KeyBeacon**.
6. **Verify**: `~/.local/share/keybeacon/venv/bin/keybeacon-daemon --probe`
   should print `layer=… name="…"`.

Notes for multi-machine use:

- The daemon finds the keyboard by its BLE service UUID among the devices that
  computer is already connected to; no address or MAC configuration is needed.
  If several KBP keyboards are connected at once, pin one with `--address` in
  `~/.config/systemd/user/keybeacon-daemon.service`.
- The install is per user (`~/.local/share/keybeacon`); repeat it for each user
  account that should see the widget.
- **Upgrade** by pulling the repository and re-running `install.sh` — it
  reinstalls the daemon and restarts it.
- **Uninstall** with `host/keybeacon-widget/uninstall.sh`.

## Install

```bash
host/keybeacon-widget/install.sh
```

This creates a venv in `~/.local/share/keybeacon`, installs and starts the
`keybeacon-daemon` user service, and installs the `org.bek.keybeacon` widget.
Then right-click your panel → **Add Widgets** → **KeyBeacon**.

## Verify

```bash
~/.local/share/keybeacon/venv/bin/keybeacon-daemon --probe
journalctl --user -u keybeacon-daemon -f
```

`--probe` prints one line per state change (`layer=… name="…" mods=0x… left=…
right=… link=…`). The daemon discovers the keyboard through BlueZ; a connected
BLE keyboard stops advertising, so no scanning is involved.

## Widget settings

Right-click the widget → **Configure KeyBeacon**:

- **Show modifiers in the panel** — off by default (home-row mods flicker).
- **Ignore the auto-mouse layer (4)** — on by default; the trackball activates
  layer 4 on every movement for 700 ms.
- **Show battery in the panel** — off by default.

## Troubleshooting

- **Grey dot / "offline"** — the daemon is not running, or the keyboard is not
  connected to this computer. Check `systemctl --user status keybeacon-daemon`.
- **Wrong half's battery** — the daemon defaults to `--central-side right` (RoBa's
  central is the right half). For another board pass `--central-side left` in
  `~/.config/systemd/user/keybeacon-daemon.service`.
- **No layer names** — add `label = "NAME";` to the layer node in
  `config/roBa.keymap` and reflash.
- **AA5/AA6 absent** — intentional: the KBP 1.3 keymap characteristics are
  disabled, this widget does not read them.

## Uninstall

```bash
host/keybeacon-widget/uninstall.sh
```

## Verified on

2026-12-12, KDE Plasma 6.8.3 (Wayland), RoBa right half (`roBa_R`) with
`zmk-keybeacon v1.4.4`, keyboard `pOpPolLoPpoBa`:

- AA0–AA4 present, AA5/AA6 absent (`CONFIG_ZMK_KEYBEACON_KEYMAP=n`).
- Layer notifications observed live: `BASE ↔ MOUSE ↔ SCROLL`.
- Widget updates in the panel (verified by screenshots across layer changes).
- Per-half battery matches BlueZ: left 90%, right 93%.
- Link context `here` with the active profile slot.
- Link loss publishes `Connected=false` and clears the layer immediately; the link
  recovers without a daemon restart when the keyboard reconnects.
- A daemon restart while the keyboard is absent publishes the offline snapshot at
  startup; reinstalling (`install.sh`) restarts the daemon.

## Layout

```
daemon/    Python package (decoders, BlueZ discovery, BLE link, D-Bus service)
plasmoid/  Plasma 6 applet (pure QML)
systemd/   user unit
```

Tests: `cd daemon && .venv/bin/pytest -q`
