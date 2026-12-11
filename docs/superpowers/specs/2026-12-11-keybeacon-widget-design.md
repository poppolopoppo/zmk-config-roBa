# KeyBeacon on RoBa: firmware module + KDE Plasma 6 widget

Date: 2026-12-11
Status: proposed (awaiting approval)

## Intent

RoBa has no display. Its layer, modifier, battery and host state are invisible unless
guessed. [KeyBeacon](https://ykiewang.github.io/keybeacon/) solves this by exposing a
keyboard's live state over a custom BLE GATT service (KBP protocol) and drawing it in a
desktop widget. The official app is macOS/Windows only; this work brings the same state
to this Linux/KDE desktop.

Two deliverables:

1. **Firmware**: add the `zmk-keybeacon` Zephyr module to the RoBa right (central) half and
   label the keymap layers so they have human-readable names.
2. **Host**: a KDE Plasma 6 widget (plasmoid) fed by a small user-level BLE daemon, showing
   the live layer, held modifiers, battery per half, active profile and output endpoint.

## Goals

- The panel shows the active layer name and a connection state within ~1 s of a change.
- The popup shows modifiers, battery (left/right), profile slot and USB/BLE output.
- No polling of the radio: state arrives by GATT notification only (idle keyboard = no
  traffic, matching KBP §5).
- Everything runs as the normal user; no root daemon, no network listeners.
- Firmware change is minimal and reversible (two config edits + layer labels).
- Reuses the vendor module unmodified (pinned tag), never a fork.

## Non-goals

- Windows/macOS clients.
- Keymap HUD / keymap viewer (KBP 1.3+ AA6/AA7 decoding is out of scope for v1).
- Any input functionality: the widget only reads state, never sends keys.
- ZMK Studio, keymap editing or battery charging control.
- Support for keyboards other than RoBa (the daemon is generic, but only this board is tested).

## Anti-goals

- A widget that makes the radio busy while idle, or that displays stale state as current.
- Anything requiring root or a system-wide service.
- Blocking or delaying typing (the GATT link must never affect HID).
- Silent divergence from the KBP spec: malformed frames are dropped, not guessed.

## Constraints

- Board: Seeed XIAO BLE (nRF52840), split; `roBa_R` is central (`CONFIG_ZMK_SPLIT_ROLE_CENTRAL`),
  which is the role KeyBeacon requires. `roBa_L` and `settings_reset` must not link it.
- ZMK pinned to `v0.3-branch` (tip `acfd8e5`). The module's configure-time probe requires six
  symbols; all are present in that branch's headers:
  `zmk_endpoints_selected`, `zmk_ble_active_profile_is_connected`,
  `zmk_ble_active_profile_index`, `zmk_ble_active_profile_is_open`,
  `zmk_ble_profile_index`, `zmk_physical_layouts_get_selected`,
  `zmk_keymap_get_layer_binding_at_idx`. Actual compilation is unproven until CI runs.
- Desktop: KDE Plasma 6.8.3 on Wayland, BlueZ present, keyboard already connected as HID.
  Normal-user GATT access was verified (battery characteristic read = 92%).
- Plasma 6.8 ships `org.kde.plasma.workspace.dbus` (Properties, SignalWatcher, SessionBus),
  so a pure-QML plasmoid can consume session D-Bus without a C++ plugin.
- The keyboard stops advertising while connected; discovery must enumerate already-connected
  BlueZ devices (KBP §2), not scan.
- **The module assumes the central half is the left half.** `keybeacon.c` fills AA3 `[0]` from
  the central's own battery and AA3 `[1]` from peripheral slot 0, and sets AA2 `split_link`
  bit 0 for the central unconditionally and bit 1 for the peripheral. RoBa's central is the
  **right** half and its only peripheral is the **left**, so a literal reading swaps every
  per-half value. The mapping must be corrected on the host side; the module is not forked.
- `Device1.UUIDs` is advertising/SDP-derived and may not list GATT-only services, so it is not
  a reliable KBP predicate. The authoritative source is the `GattService1` objects under a
  connected, `ServicesResolved=true` device (verified on this machine).

## Approaches considered

1. **Python BLE daemon + pure-QML plasmoid over session D-Bus** *(chosen)*. Mature BLE library
   (`bleak`), native QML D-Bus types already installed, two small components.
2. **C++ QtBluetooth plasmoid plugin**. One package, no Python, but requires a compiled Qt6
   plugin and slower iteration; rejected for v1.
3. **Pure-QML plasmoid + one-shot helper polled by QML**. Fewest files, but loses notifications
   and wakes the radio every poll; rejected as it violates the no-idle-traffic goal.

The human partner picked 1.

## Design

### Repository layout (decision: keep it in this repo)

```
config/west.yml                       # + ykiewang remote, zmk-keybeacon v1.4.4
config/roBa.keymap                    # + label per layer
boards/shields/roBa/roBa_R.conf       # + CONFIG_ZMK_KEYBEACON=y
host/keybeacon-widget/
  README.md                           # install, flash order, troubleshooting
  install.sh  uninstall.sh
  systemd/keybeacon-daemon.service    # user unit
  daemon/
    pyproject.toml
    keybeacon_daemon/kbp.py           # pure decoders (unit-tested)
    keybeacon_daemon/ble.py           # bleak link manager + discovery
    keybeacon_daemon/service.py       # D-Bus service export
    keybeacon_daemon/__main__.py      # entry point + CLI probe mode
    tests/test_kbp.py
  plasmoid/org.bek.keybeacon/
    metadata.json
    contents/ui/main.qml
    contents/ui/Compact.qml
    contents/ui/Full.qml
    contents/config/main.xml
    contents/config/config.qml
```

Rationale for in-repo: the widget encodes this keymap's layer names and the two-half layout,
and it is installed and versioned with the firmware it talks to. It stays under `host/` so the
firmware tree is untouched.

### Firmware changes

1. `config/west.yml`:
   ```yaml
   remotes:
     - name: ykiewang
       url-base: https://github.com/ykiewang
   projects:
     - name: zmk-keybeacon
       remote: ykiewang
       revision: v1.4.4
   ```
2. `boards/shields/roBa/roBa_R.conf`:
   ```conf
   CONFIG_ZMK_KEYBEACON=y
   # v1 widget reads layer/mods + connectivity + battery + host-link only.
   # The KBP 1.3 keymap characteristic (AA5/AA6) costs a 4 KB buffer and a full
   # 10-layer × 43-key serialization on every request; not used by this widget.
   CONFIG_ZMK_KEYBEACON_KEYMAP=n
   ```
   Connectivity, Battery and Host-Link keep their `default y`.
3. `config/roBa.keymap`: add `label = "..."` to every layer node so
   `zmk_keymap_layer_name()` is non-empty (without it KBP sends a 2-byte payload and the widget
   falls back to `L4`):
   `default_layer → BASE`, then `FUNCTION, NUM, ARROW, MOUSE, SCROLL, SERVICE, SNIPE,
   GAMING, ACCENTS` unchanged.
4. No `build.yaml` change: the module's cmake guard links only when
   `CONFIG_ZMK_KEYBEACON AND CONFIG_ZMK_BLE AND (NOT ZMK_SPLIT OR ZMK_SPLIT_ROLE_CENTRAL)`.
   CI output is checked to confirm `keybeacon.c` appears in the `roBa_R` image only.
5. Verification: push a branch; `build.yml` (reusable ZMK workflow on `v0.3-branch`) builds all
   three targets. If configure fails on the symbol probe, `revision`/`west.yml` is re-checked
   first; the escape hatch `CONFIG_ZMK_KEYBEACON_ALLOW_INCOMPATIBLE_ZMK=y` is a last resort and
   must be recorded in `.conf` with a comment. If compilation fails on a real API mismatch, stop
   and report — do not fork/patch the module.

### Daemon (`keybeacon-daemon`)

Python 3.11+, venv, dependencies: `bleak` (BlueZ backend via `dbus-fast`, which is also used
for the session-bus export). Runs as a `systemd --user` service bound to the graphical session.

- **Discovery**: wait for a connected device with `ServicesResolved=true` on the system bus, then
  walk its `org.bluez.GattService1` children and match UUID `AA440AA0-...`. `Device1.UUIDs` is
  used only as a fast pre-filter, never as the predicate. Other connected peripherals are only
  read for their service list; the daemon connects to nothing without the KBP service. Optional
  `--address`/unit `Environment=` override; retry every 5 s while nothing matches.
- **Topology correction**: the daemon takes `--central-side right|left` (default `right` for
  RoBa) and maps every per-half field to the **physical** half before publishing, so the rest of
  the system never sees the module's left-central assumption:
  - AA3 byte 0 = central → `BatteryRight`; byte 1 = peripheral → `BatteryLeft`.
  - AA2 `split_link` bit 0 = central → `SplitRightOnline`; bit 1 = peripheral → `SplitLeftOnline`.
  - AA2 `charging_flags` bit 0 = central → `ChargingRight`; bit 1 = peripheral → `ChargingLeft`.
  With `--central-side left` the mapping is the identity.
- **Subscription**: read `AA1` once, then `start_notify`; subscribe to `AA2`/`AA3` when present,
  and read `AA4` once per connection (read-only, no CCC). Re-read and re-subscribe on every
  reconnect (KBP §14.5).
- **Decoding** (`kbp.py`, pure functions):
  - AA1: `layer_index:u8`, `mods:u8`, `layer_name:utf8`; reject `len < 2`; empty/undecodable
    name falls back to `L{index}`.
  - mods: HID bitmask, merged into Shift/Ctrl/Alt/Gui for display.
  - AA2 (7 bytes): capability bits, host_state bit0 connected, profile index (bits 0–6, bit7
    open), max slots, split link bits, output endpoint (0 unknown / 1 USB / 2 BLE), charging
    bits; drop `< 7`, ignore tail.
  - AA3: 1 byte (integer) or 2 bytes (split); `255` = unavailable sentinel, values > 100 invalid.
  - AA4 (1 byte, read-only): bits 0–6 = the profile slot of **this** BLE connection (0 = not
    determined). Combined with AA2's active profile this yields `LinkContext`
    (`here` / `elsewhere` / `unknown`); per KBP no "in use here" claim is made when AA4 returns 0
    or is absent.
- **D-Bus (session bus)**: service `org.bek.KeyBeacon`, object `/org/bek/KeyBeacon`,
  interface `org.bek.KeyBeacon`.
  - Properties: `Connected b`, `DeviceName s`, `LayerIndex u`, `LayerName s`, `Mods u`,
    `Shift b`, `Ctrl b`, `Alt b`, `Gui b`, `BatteryLeft i`, `BatteryRight i` (`-1` unknown),
    `ChargingLeft b`, `ChargingRight b`, `Profile u`, `ProfileMax u`, `ProfileOpen b`,
    `ThisHostSlot u` (0 = unknown), `LinkContext s` (`"here"|"elsewhere"|"unknown"`),
    `Output s` (`"usb"|"ble"|"unknown"`), `SplitLeftOnline b`, `SplitRightOnline b`,
    `Capabilities u`. All per-half values are **physical** halves, already corrected for the
    module's left-central assumption.
  - `org.freedesktop.DBus.Properties` is implemented by `dbus-fast`; every change emits
    `PropertiesChanged`, which the plasmoid consumes natively.
  - On link loss: `Connected=false` and layer/modifier fields are cleared (never show stale
    state as current, KBP §7.4).
- **Reconnect**: exponential backoff 1 s → 10 s, reset on success. A GATT error must never exit
  the process (systemd `Restart=always` is a backstop).
- **CLI**: `keybeacon-daemon --probe` prints decoded state lines (same parser) so the link can be
  validated before the widget exists.

### Plasmoid (`org.bek.keybeacon`)

Pure QML, Plasma 6 API (`PlasmoidItem`), imports `org.kde.plasma.workspace.dbus` and Kirigami.

- `Properties { busType: BusType.Session; service: "org.bek.KeyBeacon";
  path: "/org/bek/KeyBeacon"; iface: "org.bek.KeyBeacon" }`, plus a `SignalWatcher` as fallback
  trigger if `propertiesChanged` proves unreliable under rapid layer changes.
- **Compact** (panel): connection dot (green in use / grey down) + layer name, truncated to a
  small pill; modifiers hidden by default (home-row mods would flicker on every keystroke).
  Layer `MOUSE` (4) is suppressed in compact by default because AutoMouse activates it on every
  trackball movement for 700 ms.
- **Full** (popup): keyboard name, layer index + name, four modifier chips, battery bars for
  physical left/right with unknown sentinel and charging bolts, link context
  (`in use here` / `active elsewhere (slot n)` / `link unknown`), profile `n/max` (open slot
  shown), output endpoint, split link. All unknown values render as `—`, never as `0`.
- When no service/`Connected=false`: grey dot, `offline`, popup explains "daemon not running or
  keyboard disconnected".
- Config (`main.xml`): `showModifiersInCompact` (default false), `ignoreAutoMouseLayer`
  (default true), `showBatteryInCompact` (default false). No other settings in v1.

### Install / uninstall

`install.sh`:
1. create `~/.local/share/keybeacon/venv` and install the daemon package;
2. install + enable `keybeacon-daemon.service` (`systemctl --user daemon-reload`,
   `enable --now`);
3. `kpackagetool6 -t Plasma/Applet -i plasmoid/org.bek.keybeacon`;
4. print "add the KeyBeacon widget to your panel".

`uninstall.sh` reverses all four, leaving no residual service or package.

## Testing

- **Decoders**: `pytest` golden vectors from KBP §6 and §14 — `00 00 "BASE"`, `01 01 "NAVI"`,
  `02 00` → `L2`, 1-byte frame rejected, `mods=0x22` → Shift; AA2 7-byte field decode and `<7`
  drop; AA3 1-byte/2-byte, `255` sentinel, 101–254 invalid; AA2 capability inconsistency rules;
  topology mapping with `--central-side right` (byte 0 → right) and `left` (byte 0 → left);
  AA4 0 / non-zero → `LinkContext` unknown/here/elsewhere.
- **Firmware**: CI build of all three targets on a pushed branch; check the build log for
  `keybeacon.c` in `roBa_R` only, and for `AA5`/`AA6` being absent from the GATT table.
- **Hardware acceptance** (manual checklist): `--probe` prints BASE on idle, changes with each
  layer key and modifier press; then the widget mirrors it; battery is compared **per half**
  against the two BlueZ battery services (left value lands on the left bar); switching the
  keyboard off/disconnecting flips to offline within a few seconds; a second bonded host is
  switched to and the popup says `active elsewhere`; idle keyboard produces no repeated
  notifications.
- **Hygiene**: `ruff`/`pytest` in CI is optional (not required for v1); shellcheck for install
  scripts.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Module compiles against ZMK `v0.3-branch` but `keybeacon.c` hits an unprobed API difference | CI first; escape hatch only if symbols are fine; otherwise stop and report, do not fork |
| `bleak.connect()` to a device already connected as HID | Verified GATT read works as user; daemon tolerates `AlreadyConnected`/`InProgress` and retries; fallback is direct `dbus-fast` GATT |
| Discovery finds nothing because `Device1.UUIDs` omits GATT services | Enumerate `GattService1` objects under connected, `ServicesResolved=true` devices; `UUIDs` is only a pre-filter |
| Per-half values inverted (module assumes left-central) | `--central-side right` mapping in the daemon before the D-Bus surface; per-half acceptance check |
| Keymap characteristic wastes flash/RAM | `CONFIG_ZMK_KEYBEACON_KEYMAP=n`; v1 never reads AA5/AA6 |
| QML `Properties` misses rapid `PropertiesChanged` bursts | `SignalWatcher` + explicit `SessionBus.asyncCall` fallback; probe shows whether bursts are coalesced |
| AutoMouse layer / home-row mods make the pill flicker | Compact hides mods and ignores layer 4 by default; popup shows truth |
| GATT traffic affects typing | Notifications only, change-suppressed by firmware; no polling |
| ZMK Studio RPC and KeyBeacon share the link | Both are standard GATT clients; no shared state; verified during acceptance |

## Calls made after review

These were open questions a builder reviewer raised; each was verified against the module
source, Kconfig or the live BlueZ tree and settled here:

- **Per-half mapping** — corrected in the daemon (`--central-side`, default `right`), so the
  D-Bus surface and widget always speak physical halves.
- **Discovery** — `GattService1` enumeration under connected devices is the predicate;
  `Device1.UUIDs` is only a pre-filter.
- **Keymap characteristic** — disabled (`CONFIG_ZMK_KEYBEACON_KEYMAP=n`), since v1 does not read
  the keymap HUD and the 4 KB buffer + serialization is dead weight.
- **KBP 1.2 host-link** — included: AA4 is read once per connection and exposed as
  `ThisHostSlot`/`LinkContext`, so the popup can say "in use here" vs "active elsewhere".

## Left to the builder

- Exact QML layout/styling, icons and colour choices within Kirigami/Plasma theme.
- Whether the compact dot is also a click target for the popup (Plasma default behaviour may
  already cover it).
- D-Bus property naming details inside the daemon and whether to expose a `GetSnapshot` method.
- Daemon logging format and log location (`journalctl --user -u keybeacon-daemon`).
- Python packaging details (pyproject vs. plain requirements) and extra dev tooling.
