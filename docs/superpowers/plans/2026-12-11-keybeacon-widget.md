# KeyBeacon on RoBa Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the `zmk-keybeacon` module to RoBa's central half and ship a user-level BLE daemon plus a pure-QML Plasma 6 widget that shows the live layer, modifiers, battery, link context and output endpoint.

**Architecture:** Firmware exposes KBP characteristics (AA1 status, AA2 connectivity, AA3 battery, AA4 host-link) from the right/central half. A `systemd --user` Python daemon (`bleak`) discovers the already-connected keyboard over BlueZ, subscribes to notifications, corrects the module's left-central assumption, and publishes `org.bek.KeyBeacon` on the session bus. A pure-QML plasmoid consumes that bus with `org.kde.plasma.workspace.dbus`.

**Tech Stack:** ZMK/Zephyr module v1.4.4, Python 3.11+ (`bleak`, `dbus-fast`), pytest, Qt 6 / Plasma 6.8 QML, KPackage, systemd user units.

**Spec:** `docs/superpowers/specs/2026-12-11-keybeacon-widget-design.md`

## Global Constraints

- Pin `zmk-keybeacon` to `revision: v1.4.4`; never track `main`, never fork or patch the module.
- `roBa_R` is central: `CONFIG_ZMK_KEYBEACON=y` and `CONFIG_ZMK_KEYBEACON_KEYMAP=n` go in `boards/shields/roBa/roBa_R.conf` only.
- The daemon's `--central-side` defaults to `right`; all published per-half values are **physical** halves.
- Discovery predicate is `org.bluez.GattService1` UUID `AA440AA0-F5ED-4C48-84A1-8062D20D3D55`; `Device1.UUIDs` is only a pre-filter.
- KBP decoding: AA1 min 2 bytes, AA2 exactly 7+ bytes (ignore tail), AA3 1 or 2 bytes with `255`/`>100` = unknown, AA4 1 byte bits 0–6.
- No radio polling; notifications only. Idle keyboard = no traffic.
- No root, no system-wide service, no network listeners. Session bus + system bus reads only.
- Layer labels in `config/roBa.keymap`: `default_layer → BASE`; `FUNCTION`, `NUM`, `ARROW`, `MOUSE`, `SCROLL`, `SERVICE`, `SNIPE`, `GAMING`, `ACCENTS` keep their names.
- Plasma 6.8 QML API only: `import org.kde.plasma.workspace.dbus as DBus`, `DBus.Properties`, `DBus.SignalWatcher`, `DBus.BusType.Session`.
- Python dependency floors: `bleak>=3.1`, `dbus-fast>=5.2`, `pytest>=9`.
- Execute in an isolated worktree or feature branch (see `superpowers:using-git-worktrees`); all commits below go there.

## Review Focus

1. **Daemon starts before the keyboard connects or BlueZ services are unresolved** — it must recover on its own and turn online, with no manual restart. (Task 3 tests + Task 8).
2. **Daemon or plasmoid restarts while the keyboard is connected** — the link must re-READ before re-subscribing so the first shown value is current, not blank/stale. (Task 4).
3. **Malformed/truncated GATT frames** — dropped, previous state retained, process never crashes. (Tasks 2 and 4).
4. **Sentinel/unknown values** (`255`, `101–254`, output `3+`, AA4 `0`) — render as unknown/`—`, never as a plausible fake number. (Tasks 2 and 5).
5. **Fast typing with home-row mods** produces notification bursts — the last state must win and the UI must not freeze. (Tasks 4, 5 manual + Task 6).

---

### Task 1: Firmware module, layer labels, CI proof

**Files:**
- Modify: `config/west.yml`
- Modify: `boards/shields/roBa/roBa_R.conf`
- Modify: `config/roBa.keymap` (layer nodes at lines ~1657–1760)
- Test: `tests/test_keybeacon_config.py` (create)

**Interfaces:**
- Consumes: nothing.
- Produces: the KBP GATT service on the right half; layer names `BASE`, `FUNCTION`, `NUM`, `ARROW`, `MOUSE`, `SCROLL`, `SERVICE`, `SNIPE`, `GAMING`, `ACCENTS`.

- [ ] **Step 1: Write the failing test**

Create `tests/test_keybeacon_config.py`:

```python
"""Firmware config for KeyBeacon: pinned module, central-only enable, layer labels."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYERS = {
    "default_layer": "BASE",
    "FUNCTION": "FUNCTION",
    "NUM": "NUM",
    "ARROW": "ARROW",
    "MOUSE": "MOUSE",
    "SCROLL": "SCROLL",
    "SERVICE": "SERVICE",
    "SNIPE": "SNIPE",
    "GAMING": "GAMING",
    "ACCENTS": "ACCENTS",
}


class KeyBeaconFirmwareTests(unittest.TestCase):
    def test_module_is_pinned(self):
        west = (ROOT / "config/west.yml").read_text()
        self.assertIn("url-base: https://github.com/ykiewang", west)
        project = re.search(r"- name: zmk-keybeacon\n\s+remote: ykiewang\n\s+revision: (\S+)", west)
        self.assertIsNotNone(project)
        self.assertEqual(project.group(1), "v1.4.4")

    def test_central_config_enables_status_only(self):
        conf = (ROOT / "boards/shields/roBa/roBa_R.conf").read_text()
        self.assertRegex(conf, r"(?m)^CONFIG_ZMK_KEYBEACON=y$")
        self.assertRegex(conf, r"(?m)^CONFIG_ZMK_KEYBEACON_KEYMAP=n$")
        left = (ROOT / "boards/shields/roBa/roBa_L.conf").read_text()
        self.assertNotIn("CONFIG_ZMK_KEYBEACON", left)

    def test_every_layer_has_a_label(self):
        keymap = (ROOT / "config/roBa.keymap").read_text()
        for node, label in LAYERS.items():
            body = re.search(rf"^\s{{8}}{node} \{{(.*?)^\s{{8}}\}};", keymap, re.S | re.M)
            self.assertIsNotNone(body, f"layer node {node} not found")
            self.assertIn(f'label = "{label}";', body.group(1), node)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m unittest tests.test_keybeacon_config -v`
Expected: FAIL — `zmk-keybeacon` project missing and labels missing.

- [ ] **Step 3: Add the module to `config/west.yml`**

Add the remote and project, leaving existing entries untouched; the result is:

```yaml
manifest:
  remotes:
    - name: zmkfirmware
      url-base: https://github.com/zmkfirmware
    - name: kumamuk-git
      url-base: https://github.com/kumamuk-git
    - name: ykiewang
      url-base: https://github.com/ykiewang
  projects:
    - name: zmk
      remote: zmkfirmware
      revision: v0.3-branch
      import: app/west.yml
    - name: zmk-pmw3610-driver
      remote: kumamuk-git
      revision: main
    - name: zmk-keybeacon
      remote: ykiewang
      revision: v1.4.4
  self:
    path: config
```

- [ ] **Step 4: Enable the module in `roBa_R.conf`**

Append at the end of the file, in the existing Japanese-comment style:

```conf
# KeyBeacon: BLE GATT で現在のレイヤー/修飾キーを公開する Zephyr モジュール
CONFIG_ZMK_KEYBEACON=y
# KBP 1.3 のキーマップ特性 (AA5/AA6) は 4KB バッファと全レイヤー走査を伴うため無効化
# (ホスト側ウィジェットはレイヤー名・電池・接続状態のみを使用)
CONFIG_ZMK_KEYBEACON_KEYMAP=n
```

- [ ] **Step 5: Label every layer**

In each layer node immediately after the opening brace, add `label = "<name>";` per the map above, e.g.:

```dts
        default_layer {
            label = "BASE";
            bindings = <
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_keybeacon_config -v`
Expected: PASS (3 tests).

Run: `python3 -m unittest discover -s tests -v`
Expected: all tests pass (the existing `test_host_os.py` suite too).

- [ ] **Step 7: Commit**

```bash
git add config/west.yml boards/shields/roBa/roBa_R.conf config/roBa.keymap tests/test_keybeacon_config.py
git commit -m "feat(firmware): add zmk-keybeacon and label keymap layers"
```

- [ ] **Step 8: Push and verify the CI build**

```bash
git push -u origin HEAD
gh run list --branch "$(git branch --show-current)" --workflow build.yml --limit 1
gh run watch "$(gh run list --branch "$(git branch --show-current)" --workflow build.yml --limit 1 --json databaseId --jq '.[0].databaseId')" --exit-status
```

Expected: run succeeds; `roBa_R`, `roBa_L` and `settings_reset` artifacts exist. The configure log must contain exactly one `[zmk-keybeacon 1.4.4] ZMK revision check:` line (the `roBa_R` target):

```bash
gh run view "$(gh run list --branch "$(git branch --show-current)" --workflow build.yml --limit 1 --json databaseId --jq '.[0].databaseId')" --log \
  | grep -c "zmk-keybeacon 1.4.4"
```

Expected: `1`. If the probe fails, re-check the `revision`; use `CONFIG_ZMK_KEYBEACON_ALLOW_INCOMPATIBLE_ZMK=y` only if the symbols are present, with a comment. If compilation fails on a real API mismatch, stop and report — do not patch the module.

---

### Task 2: Daemon package and KBP decoders

**Files:**
- Create: `host/keybeacon-widget/daemon/pyproject.toml`
- Create: `host/keybeacon-widget/daemon/keybeacon_daemon/__init__.py`
- Create: `host/keybeacon-widget/daemon/keybeacon_daemon/kbp.py`
- Test: `host/keybeacon-widget/daemon/tests/test_kbp.py`

**Interfaces:**
- Consumes: nothing.
- Produces (used by Tasks 4 and 5):
  - `class MalformedFrame(ValueError)`
  - `@dataclass(frozen=True) Status(layer_index:int, mods:int, layer_name:str)` with `display_name -> str`
  - `@dataclass(frozen=True) Modifiers(shift:bool, ctrl:bool, alt:bool, gui:bool)`
  - `@dataclass(frozen=True) Connectivity(is_split:bool, host_connected:bool, has_profile:bool, profile_index:int, profile_open:bool, profile_max:int, split_central_online:bool, split_peripheral_online:bool, output:str)`
  - `@dataclass(frozen=True) Battery(is_split:bool, central:int, peripheral:int)`
  - `@dataclass(frozen=True) Physical(is_split:bool, battery_left:int, battery_right:int, left_online:bool, right_online:bool, left_charging:bool, right_charging:bool)`
  - `@dataclass(frozen=True) KbpState(status:Status, modifiers:Modifiers, connectivity:Connectivity|None, physical:Physical|None, this_host_slot:int, link_context:str)`
  - `decode_status(payload:bytes)->Status`, `decode_modifiers(mods:int)->Modifiers`, `decode_connectivity(payload:bytes)->Connectivity`, `decode_battery(payload:bytes, is_split:bool)->Battery`, `decode_host_link(payload:bytes)->int`, `link_context(this_host_slot:int, active_profile:int)->str`, `to_physical(connectivity:Connectivity, battery:Battery|None, central_side:str)->Physical`, `build_state(status_payload:bytes, conn_payload:bytes|None, battery_payload:bytes|None, host_link_payload:bytes|None, central_side:str)->KbpState`

- [ ] **Step 1: Create the package skeleton**

`host/keybeacon-widget/daemon/pyproject.toml`:

```toml
[project]
name = "keybeacon-daemon"
version = "0.1.0"
description = "KeyBeacon KBP BLE daemon for a Plasma widget"
requires-python = ">=3.11"
dependencies = ["bleak>=3.1", "dbus-fast>=5.2"]

[project.optional-dependencies]
dev = ["pytest>=9"]

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools]
packages = ["keybeacon_daemon"]
```

`host/keybeacon-widget/daemon/keybeacon_daemon/__init__.py`: empty file.

- [ ] **Step 2: Write the failing tests**

Create `host/keybeacon-widget/daemon/tests/test_kbp.py`:

```python
import pytest

from keybeacon_daemon.kbp import (
    MalformedFrame,
    build_state,
    decode_battery,
    decode_connectivity,
    decode_host_link,
    decode_modifiers,
    decode_status,
    link_context,
    to_physical,
)

CONN_ALL = bytes([0x7F, 0x03, 0x82, 0x05, 0x03, 0x02, 0x03])


def test_status_base():
    s = decode_status(b"\x00\x00BASE")
    assert (s.layer_index, s.mods, s.layer_name) == (0, 0, "BASE")
    assert s.display_name() == "BASE"


def test_status_without_name_falls_back_to_index():
    s = decode_status(b"\x02\x00")
    assert s.layer_name == ""
    assert s.display_name() == "L2"


def test_status_short_frame_rejected():
    with pytest.raises(MalformedFrame):
        decode_status(b"\x02")


def test_status_invalid_utf8_falls_back():
    s = decode_status(b"\x01\x00\xff\xfe")
    assert s.display_name() == "L1"


def test_modifiers_merge_left_and_right():
    m = decode_modifiers(0x22)
    assert (m.shift, m.ctrl, m.alt, m.gui) == (True, False, False, False)
    m = decode_modifiers(0xFF)
    assert (m.shift, m.ctrl, m.alt, m.gui) == (True, True, True, True)


def test_connectivity_layout():
    c = decode_connectivity(CONN_ALL)
    assert c.is_split and c.host_connected and c.has_profile
    assert (c.profile_index, c.profile_open, c.profile_max) == (2, True, 5)
    assert c.split_central_online and c.split_peripheral_online
    assert c.output == "ble"
    assert c.left_charging and c.right_charging


def test_connectivity_ignores_fields_without_capability():
    c = decode_connectivity(bytes([0x00, 0x00, 0x00, 0x00, 0x00, 0xFF, 0x03]))
    assert not c.has_profile
    assert c.profile_index == 0
    assert c.output == "unknown"
    assert not c.left_charging and not c.right_charging


def test_connectivity_drops_split_link_without_is_split():
    c = decode_connectivity(bytes([0x08, 0x00, 0x00, 0x00, 0x03, 0x00, 0x00]))
    assert not c.split_central_online and not c.split_peripheral_online


def test_connectivity_length_rules():
    with pytest.raises(MalformedFrame):
        decode_connectivity(bytes(6))
    assert decode_connectivity(CONN_ALL + b"\xff").output == "ble"


def test_battery_integer_and_split():
    assert decode_battery(b"\x5c", is_split=False).central == 92
    b = decode_battery(b"\x5c\xff", is_split=True)
    assert (b.central, b.peripheral) == (92, -1)


def test_battery_invalid_values_are_unknown():
    assert decode_battery(b"\x65", is_split=False).central == -1   # 101
    assert decode_battery(b"\xff", is_split=False).central == -1   # 255


def test_battery_length_rules():
    with pytest.raises(MalformedFrame):
        decode_battery(b"\x5c\x5c", is_split=False)
    with pytest.raises(MalformedFrame):
        decode_battery(b"\x5c", is_split=True)
    with pytest.raises(MalformedFrame):
        decode_battery(b"\x5c\x5c\x5c", is_split=True)


def test_host_link_bits_and_length():
    assert decode_host_link(b"\x03") == 3
    assert decode_host_link(b"\x83") == 3
    with pytest.raises(MalformedFrame):
        decode_host_link(b"")


def test_link_context():
    assert link_context(2, 2) == "here"
    assert link_context(2, 1) == "elsewhere"
    assert link_context(0, 1) == "unknown"
    assert link_context(2, 0) == "unknown"


def test_physical_mapping_for_right_central():
    conn = decode_connectivity(CONN_ALL)
    battery = decode_battery(b"\x5c\x37", is_split=True)   # central 92, peripheral 55
    p = to_physical(conn, battery, central_side="right")
    assert (p.battery_left, p.battery_right) == (55, 92)
    assert p.left_online and p.right_online
    assert p.left_charging and p.right_charging


def test_physical_mapping_for_left_central_is_identity():
    conn = decode_connectivity(CONN_ALL)
    battery = decode_battery(b"\x5c\x37", is_split=True)
    p = to_physical(conn, battery, central_side="left")
    assert (p.battery_left, p.battery_right) == (92, 55)


def test_physical_mapping_without_optional_characteristics():
    p = to_physical(decode_connectivity(bytes([0x00] * 7)), None, central_side="right")
    assert not p.is_split
    assert (p.battery_left, p.battery_right) == (-1, -1)


def test_build_state_full():
    state = build_state(b"\x01\x00NAVI", CONN_ALL, b"\x5c\x37", b"\x02", "right")
    assert state.status.display_name() == "NAVI"
    assert state.physical.battery_right == 92
    assert state.this_host_slot == 2
    assert state.link_context == "here"


def test_build_state_without_optional_characteristics():
    state = build_state(b"\x00\x00BASE", None, None, None, "right")
    assert state.connectivity is None
    assert state.physical is None
    assert state.this_host_slot == 0
    assert state.link_context == "unknown"
```

- [ ] **Step 3: Run the tests to verify they fail**

```bash
cd host/keybeacon-widget/daemon
python3 -m venv .venv
.venv/bin/pip install -q -e '.[dev]'
.venv/bin/pytest -q
```

Expected: collection error — `keybeacon_daemon.kbp` does not exist.

- [ ] **Step 4: Implement `kbp.py`**

Implement the dataclasses and functions with the exact signatures above. Rules to encode:

- `decode_status`: `len < 2` → `MalformedFrame`; `layer_name = payload[2:].decode("utf-8", "ignore")`; `display_name()` returns `layer_name` or `f"L{layer_index}"`.
- `decode_modifiers`: merge bits per KBP §4.1 (`0x01|0x10` ctrl, `0x02|0x20` shift, `0x04|0x40` alt, `0x08|0x80` gui).
- `decode_connectivity`: `len < 7` → `MalformedFrame`; capability gating per KBP §14.3.2 — `has_split_link` requires `is_split`; charging bits require their capability bits and `has_right_charging` requires `is_split`; output `0`/`3..255` → `"unknown"`, `1` → `"usb"`, `2` → `"ble"`; ignore bytes 7+.
- `decode_battery`: exact length by `is_split`; `0..100` kept, anything else → `-1`.
- `decode_host_link`: `len != 1` → `MalformedFrame`; `payload[0] & 0x7F`.
- `link_context`: `0` for either slot → `"unknown"`; equal → `"here"`; otherwise `"elsewhere"`.
- `to_physical`: `central_side == "left"` is identity; `"right"` swaps central/peripheral for battery, online and charging. Non-split battery → `(central, -1)` for left/right respectively; no battery → `(-1, -1)`; missing capabilities → `False`/`-1`.
- `build_state`: decode each present payload; `connectivity`/`physical` are `None` when AA2 is absent; `this_host_slot=0` when AA4 is absent; `link_context` uses the AA2 active profile.

- [ ] **Step 5: Run the tests to verify they pass**

```bash
.venv/bin/pytest -q
```

Expected: all tests pass.

- [ ] **Step 6: Commit**

```bash
git add host/keybeacon-widget/daemon
git commit -m "feat(host): add KBP payload decoders with tests"
```

---

### Task 3: BlueZ discovery

**Files:**
- Create: `host/keybeacon-widget/daemon/keybeacon_daemon/discovery.py`
- Test: `host/keybeacon-widget/daemon/tests/test_discovery.py`

**Interfaces:**
- Consumes: nothing.
- Produces (used by Task 4):
  - `KBP_SERVICE_UUID: str = "aa440aa0-f5ed-4c48-84a1-8062d20d3d55"`
  - `find_keyboard(objects: dict[str, dict[str, dict]], service_uuid: str = KBP_SERVICE_UUID) -> str | None` — returns the `Device1.Address` of the matching connected device.
  - `find_keyboard_with_name(objects, service_uuid: str = KBP_SERVICE_UUID) -> tuple[str, str] | None` — same match, returning `(address, name)` where name is `Device1.Name`, else `Device1.Alias`, else `""`.
  - `async find_keyboard_on_bus() -> tuple[str, str] | None` — calls `org.freedesktop.DBus.ObjectManager.GetManagedObjects` on `/` of `org.bluez` on the system bus (verified: this is the only path that implements it) via `dbus_fast.aio.MessageBus(bus_type=BusType.SYSTEM)`.

- [ ] **Step 1: Write the failing tests**

Create `host/keybeacon-widget/daemon/tests/test_discovery.py`:

```python
from keybeacon_daemon.discovery import KBP_SERVICE_UUID, find_keyboard, find_keyboard_with_name

DEV = "/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF"


def objects(address="AA:BB:CC:DD:EE:FF", connected=True, resolved=True, with_service=True):
    o = {
        DEV: {
            "org.bluez.Device1": {
                "Address": address,
                "Connected": connected,
                "ServicesResolved": resolved,
            }
        }
    }
    if with_service:
        o[DEV + "/service0030"] = {"org.bluez.GattService1": {"UUID": KBP_SERVICE_UUID}}
    return o


def test_finds_connected_device_with_kbp_service():
    assert find_keyboard(objects()) == "AA:BB:CC:DD:EE:FF"


def test_service_uuid_match_is_case_insensitive():
    o = objects()
    o[DEV + "/service0030"]["org.bluez.GattService1"]["UUID"] = KBP_SERVICE_UUID.upper()
    assert find_keyboard(o) == "AA:BB:CC:DD:EE:FF"


def test_ignores_device_without_kbp_service():
    assert find_keyboard(objects(with_service=False)) is None


def test_ignores_disconnected_device():
    assert find_keyboard(objects(connected=False)) is None


def test_ignores_unresolved_services():
    assert find_keyboard(objects(resolved=False)) is None


def test_ignores_service_belonging_to_another_device():
    o = objects(with_service=False)
    other = "/org/bluez/hci0/dev_11_22_33_44_55_66"
    o[other] = {
        "org.bluez.Device1": {
            "Address": "11:22:33:44:55:66",
            "Connected": True,
            "ServicesResolved": True,
        }
    }
    o[other + "/service0030"] = {"org.bluez.GattService1": {"UUID": KBP_SERVICE_UUID}}
    assert find_keyboard(o) == "11:22:33:44:55:66"


def test_multiple_candidates_are_deterministic():
    o = objects()  # AA:BB:CC:DD:EE:FF with service
    other = "/org/bluez/hci0/dev_22_22_22_22_22_22"
    o[other] = {
        "org.bluez.Device1": {
            "Address": "22:22:22:22:22:22",
            "Connected": True,
            "ServicesResolved": True,
        }
    }
    o[other + "/service0030"] = {"org.bluez.GattService1": {"UUID": KBP_SERVICE_UUID}}
    assert find_keyboard(o) == "22:22:22:22:22:22"


def test_finds_name_from_device():
    o = objects()
    o[DEV]["org.bluez.Device1"]["Name"] = "pOpPolLoPpoBa"
    assert find_keyboard_with_name(o) == ("AA:BB:CC:DD:EE:FF", "pOpPolLoPpoBa")


def test_falls_back_to_alias_then_empty_name():
    o = objects()
    o[DEV]["org.bluez.Device1"]["Alias"] = "Keyboard"
    assert find_keyboard_with_name(o) == ("AA:BB:CC:DD:EE:FF", "Keyboard")
    del o[DEV]["org.bluez.Device1"]["Alias"]
    assert find_keyboard_with_name(o) == ("AA:BB:CC:DD:EE:FF", "")
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/bin/pytest tests/test_discovery.py -q`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement `discovery.py`**

`find_keyboard` walks each `org.bluez.Device1` object, requires `Connected is True` and `ServicesResolved is True`, then checks whether any object path beginning with `<device path>/` has `org.bluez.GattService1` with a case-folded UUID equal to `service_uuid`. Collect matches, sort by address, return the first address. `find_keyboard_with_name` performs the same walk and returns `(address, Device1.Name or Device1.Alias or "")`; `find_keyboard` delegates and drops the name.

`find_keyboard_on_bus` connects with `dbus_fast.aio.MessageBus(bus_type=BusType.SYSTEM)`, calls `org.freedesktop.DBus.ObjectManager.GetManagedObjects` on `/`, and returns `find_keyboard_with_name(reply.body[0])`.

- [ ] **Step 4: Run to verify pass**

Run: `.venv/bin/pytest tests/test_discovery.py -q`
Expected: PASS (9 tests).

- [ ] **Step 5: Commit**

```bash
git add host/keybeacon-widget/daemon/keybeacon_daemon/discovery.py host/keybeacon-widget/daemon/tests/test_discovery.py
git commit -m "feat(host): discover the connected KBP keyboard via BlueZ"
```

---

### Task 4: BLE link manager and `--probe`

**Files:**
- Create: `host/keybeacon-widget/daemon/keybeacon_daemon/link.py`
- Create: `host/keybeacon-widget/daemon/keybeacon_daemon/__main__.py`
- Modify: `host/keybeacon-widget/daemon/pyproject.toml` (add `[project.scripts]`)
- Test: `host/keybeacon-widget/daemon/tests/test_link.py`

**Interfaces:**
- Consumes: `build_state`, `MalformedFrame`, `KbpState` (Task 2); `find_keyboard`, `find_keyboard_on_bus` (Task 3).
- Produces (used by Tasks 5 and 7):
  - `AA1/AA2/AA3/AA4` UUID constants
  - `async open_keyboard(client, central_side: str, on_state: Callable[[KbpState], None] | None = None) -> KbpState` — READs AA1 first, then `start_notify` for AA1/AA2/AA3, appends AA4 and AA2/AA3 only when present; notification callbacks decode and invoke `on_state`, ignoring malformed frames.
  - `class KeyboardLink(address: str | None, central_side: str, on_state: Callable[[KbpState], None], on_device_name: Callable[[str], None] | None = None, poll_s: float = 5.0)` with `async run() -> None` (never returns; reconnect with backoff 1→10 s).
  - `def main(argv: list[str] | None = None) -> int` exposing `--probe`, `--address`, `--central-side`, `--log-level`.

- [ ] **Step 1: Write the failing tests**

Create `host/keybeacon-widget/daemon/tests/test_link.py`:

```python
import asyncio

from keybeacon_daemon.link import AA1, AA2, AA3, AA4, open_keyboard


class FakeClient:
    def __init__(self, status=b"\x00\x00BASE", conn=bytes([0x7F, 0x03, 0x82, 0x05, 0x03, 0x02, 0x03]),
                 battery=b"\x5c\x37", host_link=b"\x02", missing=()):
        self.calls = []
        self.notify = {}
        self.values = {AA1: status, AA2: conn, AA3: battery, AA4: host_link}
        self.missing = set(missing)

    async def read_gatt_char(self, uuid):
        self.calls.append(("read", uuid))
        if uuid in self.missing:
            from bleak.exc import BleakCharacteristicNotFoundError
            raise BleakCharacteristicNotFoundError(uuid)
        return self.values[uuid]

    async def start_notify(self, uuid, callback):
        self.calls.append(("notify", uuid))
        if uuid in self.missing:
            from bleak.exc import BleakCharacteristicNotFoundError
            raise BleakCharacteristicNotFoundError(uuid)
        self.notify[uuid] = callback


def test_reads_status_before_subscribing():
    client = FakeClient()
    state = asyncio.run(open_keyboard(client, central_side="right"))
    assert client.calls[0] == ("read", AA1)
    assert ("notify", AA1) in client.calls
    assert state.status.display_name() == "BASE"
    assert (state.physical.battery_left, state.physical.battery_right) == (55, 92)


def test_optional_characteristics_absent():
    client = FakeClient(missing=(AA2, AA3, AA4))
    state = asyncio.run(open_keyboard(client, central_side="right"))
    assert state.connectivity is None
    assert state.physical is None
    assert state.this_host_slot == 0


def test_malformed_notification_keeps_previous_state():
    client = FakeClient()
    seen = []
    asyncio.run(open_keyboard(client, central_side="right", on_state=seen.append))
    client.notify[AA1](None, b"\x02")      # 1 byte: malformed
    client.notify[AA1](None, b"\x03\x00NUM")
    assert [s.status.display_name() for s in seen] == ["NUM"]


def test_notification_burst_last_state_wins():
    client = FakeClient()
    seen = []
    asyncio.run(open_keyboard(client, central_side="right", on_state=seen.append))
    for name in (b"FUNCTION", b"NUM", b"ARROW", b"BASE"):
        client.notify[AA1](None, b"\x00\x00" + name)
    assert seen[-1].status.display_name() == "BASE"
    assert len(seen) == 4
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/bin/pytest tests/test_link.py -q`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement `link.py` and `__main__.py`**

- UUID constants: `AA1="aa440aa1-f5ed-4c48-84a1-8062d20d3d55"`, `AA2=…aa2`, `AA3=…aa3`, `AA4=…aa4`.
- `open_keyboard`: `status_bytes = await client.read_gatt_char(AA1)`; then `start_notify(AA1, cb)`; for AA2/AA3 try read+`start_notify`, catching `BleakCharacteristicNotFoundError` (and `BleakError` with "not found"/"does not exist") and leaving them `None`; read AA4 once, catching the same. Return `build_state(...)`.
- Notification callbacks: store the newest raw bytes per characteristic (status, connectivity, battery, host link) and, when `on_state` is not None, call `on_state(build_state(...))`, catching `MalformedFrame` and logging at debug level (keep previous state).
- `KeyboardLink(address, central_side, on_state)` calls `open_keyboard(client, central_side, on_state)`.
- `KeyboardLink.run`: loop — resolve `(address, name)` via `find_keyboard_on_bus()` when not pinned, call `on_device_name(name)` if provided, `BleakClient(address, disconnected_callback=...)` in `async with`, call `open_keyboard`, then `await asyncio.Event().wait()` until the disconnect callback sets the event; on any exception log and sleep with backoff (1 s doubling to 10 s, reset after a successful connect). Guarantee the `open_keyboard` sequencing above.
- `__main__.py`: argparse with `--probe`, `--address`, `--central-side {left,right}` (default `right`), `--log-level` (default `INFO`); `--probe` prints one line per state (`layer=0 name="BASE" mods=0x00 left=55 right=92 link=here`) and does not touch D-Bus; otherwise instantiate the Task 5 service (import lazily) and run the loop. Add `[project.scripts] keybeacon-daemon = "keybeacon_daemon.__main__:main"` to `pyproject.toml` and reinstall.

- [ ] **Step 4: Run to verify pass**

Run: `.venv/bin/pytest tests/test_link.py -q`
Expected: PASS (4 tests).

- [ ] **Step 5: Hardware check (firmware may not be flashed yet)**

Run: `.venv/bin/keybeacon-daemon --probe`
Expected: either decoded `layer=` lines (firmware flashed) or `no KBP keyboard found; retrying` every 5 s. It must not crash.

- [ ] **Step 6: Commit**

```bash
git add host/keybeacon-widget/daemon
git commit -m "feat(host): add BLE link manager and probe CLI"
```

---

### Task 5: Session D-Bus service

**Files:**
- Create: `host/keybeacon-widget/daemon/keybeacon_daemon/service.py`
- Test: `host/keybeacon-widget/daemon/tests/test_service.py`

**Interfaces:**
- Consumes: `KbpState` (Task 2); `KeyboardLink` (Task 4).
- Produces (used by Tasks 6 and 7):
  - `SERVICE="org.bek.KeyBeacon"`, `PATH="/org/bek/KeyBeacon"`, `IFACE="org.bek.KeyBeacon"`
  - `properties_for(state: KbpState | None) -> dict[str, object]` with exactly these keys: `Connected, DeviceName, LayerIndex, LayerName, Mods, Shift, Ctrl, Alt, Gui, BatteryLeft, BatteryRight, ChargingLeft, ChargingRight, Profile, ProfileMax, ProfileOpen, ThisHostSlot, LinkContext, Output, SplitLeftOnline, SplitRightOnline, Capabilities`.
  - `class KeyBeaconService(dbus_fast.service.ServiceInterface)` with `__init__(device_name: str = "")`, `update(state: KbpState | None) -> None`, `set_device_name(name: str) -> None`, `snapshot() -> dict[str, object]` (plain method, not exported), a `StateChanged` D-Bus signal emitted after each update, plus `async export(bus) -> None` and `async unexport(bus) -> None`.
  - `async run_service(central_side: str, address: str | None) -> None`.

- [ ] **Step 1: Write the failing tests**

Create `host/keybeacon-widget/daemon/tests/test_service.py`:

```python
from keybeacon_daemon.kbp import build_state
from keybeacon_daemon.service import KeyBeaconService, properties_for

CONN = bytes([0x7F, 0x03, 0x82, 0x05, 0x03, 0x02, 0x03])
STATE = build_state(b"\x01\x00NAVI", CONN, b"\x5c\x37", b"\x02", "right")


def test_properties_offline_are_unknown_not_zero():
    p = properties_for(None)
    assert p["Connected"] is False
    assert p["LayerName"] == ""
    assert (p["BatteryLeft"], p["BatteryRight"]) == (-1, -1)
    assert p["Output"] == "unknown"
    assert p["LinkContext"] == "unknown"
    assert p["SplitLeftOnline"] is False and p["SplitRightOnline"] is False


def test_properties_online():
    p = properties_for(STATE)
    assert p["Connected"] is True
    assert (p["LayerIndex"], p["LayerName"]) == (1, "NAVI")
    assert (p["BatteryLeft"], p["BatteryRight"]) == (55, 92)
    assert p["Profile"] == 2 and p["ProfileMax"] == 5 and p["ProfileOpen"] is True
    assert p["ThisHostSlot"] == 2 and p["LinkContext"] == "here"
    assert p["Output"] == "ble"
    assert p["SplitLeftOnline"] and p["SplitRightOnline"]
    assert p["ChargingLeft"] and p["ChargingRight"]


def test_service_update_exposes_new_values():
    svc = KeyBeaconService(device_name="pOpPolLoPpoBa")
    svc.update(STATE)
    assert svc.snapshot()["LayerName"] == "NAVI"
    assert svc.snapshot()["DeviceName"] == "pOpPolLoPpoBa"
    svc.update(None)
    assert svc.snapshot()["Connected"] is False
    assert svc.snapshot()["LayerName"] == ""
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/bin/pytest tests/test_service.py -q`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement `service.py`**

- `properties_for`: map `KbpState` as specified. Offline (`None`) returns the offline defaults above; `DeviceName: ""`. The service overrides `DeviceName` from its constructor.
- `KeyBeaconService`: one `@dbus_property(access=PropertyAccess.READ)` per key, each reading from `self._props`; `update()` computes `properties_for(state)`, overlays the stored device name, diffs against `self._props`, sets changed values, calls `self.emit_properties_changed(changed)` and emits the `StateChanged` signal so the plasmoid gets one coalesced signal per update. Declare the signal with dbus-fast's `@signal()` decorator and `Signal(name="StateChanged")`.
- `export`: `bus.export(PATH, service)` then `await bus.request_name(SERVICE)`; `unexport` removes both.
- `run_service`: connect the session bus (`MessageBus(bus_type=BusType.SESSION)`), request the name, build `KeyBeaconService`, pass `service.update` as `on_state` and `service.set_device_name` as `on_device_name` to `KeyboardLink(...).run()`. If another instance owns the name, log and exit non-zero (systemd restarts it).

- [ ] **Step 4: Run to verify pass**

Run: `.venv/bin/pytest -q`
Expected: all tests pass.

- [ ] **Step 5: Manual bus check**

```bash
.venv/bin/keybeacon-daemon &          # leave it running
busctl --user introspect org.bek.KeyBeacon /org/bek/KeyBeacon | head -30
kill %1
```

Expected: the interface lists the 22 properties; `Connected` is `false` while the firmware is absent.

- [ ] **Step 6: Commit**

```bash
git add host/keybeacon-widget/daemon
git commit -m "feat(host): publish keyboard state on the session bus"
```

---

### Task 6: Plasma widget

**Files:**
- Create: `host/keybeacon-widget/plasmoid/org.bek.keybeacon/metadata.json`
- Create: `host/keybeacon-widget/plasmoid/org.bek.keybeacon/contents/ui/main.qml`
- Create: `host/keybeacon-widget/plasmoid/org.bek.keybeacon/contents/ui/Backend.qml`
- Create: `host/keybeacon-widget/plasmoid/org.bek.keybeacon/contents/ui/Compact.qml`
- Create: `host/keybeacon-widget/plasmoid/org.bek.keybeacon/contents/ui/Full.qml`
- Create: `host/keybeacon-widget/plasmoid/org.bek.keybeacon/contents/config/main.xml`
- Create: `host/keybeacon-widget/plasmoid/org.bek.keybeacon/contents/config/config.qml`

**Interfaces:**
- Consumes: D-Bus interface from Task 5 (`org.bek.KeyBeacon` at `/org/bek/KeyBeacon`).
- Produces: the installed applet id `org.bek.keybeacon` used by Task 7.

- [ ] **Step 1: Read the existing plasmoid pattern**

Read `~/.local/share/plasma/plasmoids/org.bek.eeprofile/contents/ui/main.qml` for the author's Plasma 6 conventions (imports, `PlasmoidItem`, `preferredRepresentation`, Kirigami styling) and follow them.

- [ ] **Step 2: Create `metadata.json`**

```json
{
    "KPackageStructure": "Plasma/Applet",
    "X-Plasma-API-Minimum-Version": "6.0",
    "KPlugin": {
        "Id": "org.bek.keybeacon",
        "Name": "KeyBeacon",
        "Description": "Live layer, modifiers, battery and host state from a KeyBeacon keyboard",
        "Icon": "input-keyboard",
        "Version": "0.1.0",
        "License": "MIT",
        "Category": "Hardware",
        "EnabledByDefault": true,
        "Authors": [{ "Name": "Bek" }]
    }
}
```

- [ ] **Step 3: Create `contents/config/main.xml`**

KConfigXT group `General` with three entries: `showModifiersInCompact` (Bool, default `false`), `ignoreAutoMouseLayer` (Bool, default `true`), `showBatteryInCompact` (Bool, default `false`). Create `config.qml` as a `ConfigCategory`/`ConfigModule` with one page exposing the three checkboxes (labels: "Show modifiers in the panel", "Ignore the auto-mouse layer (4)", "Show battery in the panel").

- [ ] **Step 4: Create `Backend.qml`**

A `QtObject` holding:

```qml
import QtQuick
import org.kde.plasma.workspace.dbus as DBus

QtObject {
    id: backend
    property var remote: DBus.Properties {
        busType: DBus.BusType.Session
        service: "org.bek.KeyBeacon"
        path: "/org/bek/KeyBeacon"
        iface: "org.bek.KeyBeacon"
    }
    readonly property var p: remote.properties
    readonly property bool online: p["Connected"] === true
    readonly property int layerIndex: p["LayerIndex"] !== undefined ? p["LayerIndex"] : -1
    readonly property string rawLayerName: p["LayerName"] !== undefined ? p["LayerName"] : ""
    readonly property string layerName: {
        if (!online)
            return "—";
        if (rawLayerName !== "")
            return rawLayerName;
        return layerIndex >= 0 ? "L" + layerIndex : "—";
    }
    property bool ignoreAutoMouse: true
    property string lastMeaningfulLayer: "—"
    onLayerNameChanged: if (online && layerIndex !== 4) lastMeaningfulLayer = layerName
    readonly property string compactLayerName: (online && ignoreAutoMouse && layerIndex === 4) ? lastMeaningfulLayer : layerName
    readonly property bool shift: p["Shift"] === true
    readonly property bool ctrl: p["Ctrl"] === true
    readonly property bool alt: p["Alt"] === true
    readonly property bool gui: p["Gui"] === true
    readonly property int batteryLeft: p["BatteryLeft"] !== undefined ? p["BatteryLeft"] : -1
    readonly property int batteryRight: p["BatteryRight"] !== undefined ? p["BatteryRight"] : -1
    readonly property string linkContext: p["LinkContext"] !== undefined ? p["LinkContext"] : "unknown"
    readonly property int profile: p["Profile"] !== undefined ? p["Profile"] : 0
    readonly property int profileMax: p["ProfileMax"] !== undefined ? p["ProfileMax"] : 0
    readonly property bool profileOpen: p["ProfileOpen"] === true
    readonly property string output: p["Output"] !== undefined ? p["Output"] : "unknown"
    readonly property bool splitLeft: p["SplitLeftOnline"] === true
    readonly property bool splitRight: p["SplitRightOnline"] === true
    readonly property bool chargingLeft: p["ChargingLeft"] === true
    readonly property bool chargingRight: p["ChargingRight"] === true
    readonly property string deviceName: p["DeviceName"] !== undefined && p["DeviceName"] !== "" ? p["DeviceName"] : "Keyboard"

    // Fallback if PropertiesChanged bursts are missed: refresh on an explicit change signal.
    property var watcher: DBus.SignalWatcher {
        busType: DBus.BusType.Session
        service: "org.bek.KeyBeacon"
        path: "/org/bek/KeyBeacon"
        iface: "org.bek.KeyBeacon"
        function dbusStateChanged() { backend.remote.updateAll() }
    }
}
```

- [ ] **Step 5: Create `Compact.qml`**

`Item` with `property var backend`, `property bool showModifiers`, `property bool showBattery`. Row: a 6 px dot (`Kirigami.Theme.positiveTextColor` online, `disabledTextColor` offline), `backend.compactLayerName` (`font.bold`, `elide: Text.ElideRight`, maximumWidth ~60 px), optional modifier glyphs `⇧⌃⌥⌘` dimmed when inactive, optional `L/R` battery text (`—` for `-1`). Accessible name = `"KeyBeacon: " + backend.compactLayerName`.

- [ ] **Step 6: Create `Full.qml`**

`ColumnLayout` with: device name + connection dot; large layer name and `#index`; four modifier chips; two battery rows (`Left`/`Right`) showing `—` for `-1`, a `Kirigami.Icon` bolt when charging; a link row (`in use here` / `active elsewhere (slot n)` / `link unknown` computed from `backend.linkContext`); profile `n/max` (append "open" when `profileOpen`); output (`USB`/`Bluetooth`/`—`); split dots "L"/"R". When `!backend.online`, show a single centered line: "Keyboard offline — daemon stopped or keyboard disconnected".

- [ ] **Step 7: Create `main.qml`**

`PlasmoidItem` with `Plasmoid.title: "KeyBeacon"`, `toolTipMainText`/`toolTipSubText` from `backend`, `compactRepresentation: Compact { backend: backend; showModifiers: Plasmoid.configuration.showModifiersInCompact; showBattery: Plasmoid.configuration.showBatteryInCompact }`, `fullRepresentation: Full { backend: backend }`, and one `Backend { id: backend; ignoreAutoMouse: Plasmoid.configuration.ignoreAutoMouseLayer }`.

- [ ] **Step 8: Lint and install**

```bash
qmllint host/keybeacon-widget/plasmoid/org.bek.keybeacon/contents/ui/*.qml
kpackagetool6 -t Plasma/Applet -i host/keybeacon-widget/plasmoid/org.bek.keybeacon
kpackagetool6 -t Plasma/Applet -l | grep org.bek.keybeacon
```

Expected: `qmllint` reports no errors (unresolved Plasma modules may warn; syntax must be clean) and the package is listed.

- [ ] **Step 9: Visual check**

Add the widget to a panel, then with the daemon running but firmware absent it must show a grey dot and `—`; its popup must show "Keyboard offline — …". Then run the offline/online check after Task 8.

- [ ] **Step 10: Commit**

```bash
git add host/keybeacon-widget/plasmoid
git commit -m "feat(host): add KeyBeacon Plasma widget"
```

---

### Task 7: User service, installer, README

**Files:**
- Create: `host/keybeacon-widget/systemd/keybeacon-daemon.service`
- Create: `host/keybeacon-widget/install.sh`
- Create: `host/keybeacon-widget/uninstall.sh`
- Create: `host/keybeacon-widget/README.md`

**Interfaces:**
- Consumes: the daemon entry point (Task 4) and plasmoid package (Task 6).
- Produces: `install.sh` / `uninstall.sh` used by Task 8 and by the user afterwards.

- [ ] **Step 1: Create the user unit**

```ini
[Unit]
Description=KeyBeacon BLE daemon
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=%h/.local/share/keybeacon/venv/bin/keybeacon-daemon
Restart=always
RestartSec=2
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=graphical-session.target
```

- [ ] **Step 2: Create `install.sh`**

`#!/usr/bin/env bash`, `set -euo pipefail`; resolve `HERE` from `BASH_SOURCE`; `VENV="$HOME/.local/share/keybeacon/venv"`; create the venv with `python3 -m venv`; `"$VENV/bin/pip" install -q "$HERE/daemon"` (non-editable); `install -Dm644 "$HERE/systemd/keybeacon-daemon.service" "$HOME/.config/systemd/user/keybeacon-daemon.service"`; `systemctl --user daemon-reload`; `systemctl --user enable --now keybeacon-daemon.service`; install or upgrade the plasmoid (`kpackagetool6 -l` check → `-u` else `-i`); print the next steps (add widget to panel, flash the right half).

- [ ] **Step 3: Create `uninstall.sh`**

`set -euo pipefail`; `systemctl --user disable --now keybeacon-daemon.service || true`; `rm -f` the unit; `systemctl --user daemon-reload`; `kpackagetool6 -t Plasma/Applet -r org.bek.keybeacon || true`; `rm -rf "$HOME/.local/share/keybeacon"`.

- [ ] **Step 4: Create `README.md`**

Sections: what it shows; prerequisites (Plasma 6.8+, BlueZ, keyboard connected over BLE); firmware (flash order: right half first); install (`./install.sh`, add widget to panel); verify (`keybeacon-daemon --probe`, `journalctl --user -u keybeacon-daemon -f`); troubleshooting (grey dot → daemon/offline, `--central-side` for other boards, `AA5/AA6` intentionally disabled, why no Linux app is used); uninstall.

- [ ] **Step 5: Lint and test the installer round-trip**

```bash
shellcheck host/keybeacon-widget/install.sh host/keybeacon-widget/uninstall.sh
host/keybeacon-widget/install.sh
systemctl --user is-active keybeacon-daemon.service
kpackagetool6 -t Plasma/Applet -l | grep org.bek.keybeacon
host/keybeacon-widget/uninstall.sh
systemctl --user is-active keybeacon-daemon.service || echo "stopped"
```

Expected: `shellcheck` clean; after install the unit is `active` and the package listed; after uninstall the unit is stopped/absent and the package is gone.

- [ ] **Step 6: Commit**

```bash
git add host/keybeacon-widget
git commit -m "feat(host): add installer, user service and docs"
```

---

### Task 8: End-to-end acceptance on hardware

**Files:** none (verification only; fix-forward commits if something fails).

**Interfaces:**
- Consumes: all previous tasks.
- Produces: a working widget on the panel and a recorded acceptance result.

- [ ] **Step 1: Flash the right half**

Download the CI artifact for `roBa_R` (`gh run download <run-id> -n roBa_R`), put the right half in bootloader mode (double-press reset), and copy `zmk.uf2` to the mounted `XIAO-SENSE` volume:

```bash
cp <artifact>/zmk.uf2 /run/media/$USER/XIAO-SENSE/
```

Expected: the keyboard reconnects; typing still works.

- [ ] **Step 2: Confirm the GATT surface**

```bash
DEV=$(busctl --system tree org.bluez | grep -oE "/org/bluez/hci0/dev_[0-9A-F_]+$" | head -1)
for s in $(busctl --system tree org.bluez "$DEV" | grep -oE "$DEV/service[0-9]+" | sort -u); do
  busctl --system get-property org.bluez "$s" org.bluez.GattService1 UUID
done
```

Expected: exactly one `aa440aa0-…` service, plus `aa440aa1`–`aa440aa4` characteristics under it; no `aa440aa5`/`aa440aa6`. (AA5/AA6 absent confirms `CONFIG_ZMK_KEYBEACON_KEYMAP=n`.)

- [ ] **Step 3: Verify with the probe**

```bash
~/.local/share/keybeacon/venv/bin/keybeacon-daemon --probe
```

Expected: `layer=0 name="BASE"`; holding `&mo 6` shows `SERVICE`; Shift shows `mods=0x02`; releasing returns to the previous layer. Compare the two battery values with the keyboard's two GATT BAS characteristics (`2a19`, services `180f`): the **left** physical half must match the left bar. Note BlueZ's `org.bluez.Battery1` on the device is a single aggregate — do not use it for this check.

- [ ] **Step 4: Verify the widget**

Add "KeyBeacon" to a panel (right-click panel → Add Widgets). Expected: compact pill follows layer keys; popup shows battery left/right in the right places, profile `n/5`, output `Bluetooth`; switching the keyboard off flips the dot grey within a few seconds, and back on restores it after reconnect. With a second bonded host active, the popup says `active elsewhere (slot n)`.

- [ ] **Step 5: Restart/recovery checks**

```bash
systemctl --user restart keybeacon-daemon
journalctl --user -u keybeacon-daemon -n 20 --no-pager
```

Expected: on restart the daemon re-READs and re-subscribes (no blank layer state); no repeated notifications while idle; after `bluetoothctl disconnect`/`connect`, the daemon recovers without a restart.

- [ ] **Step 6: Record the result and commit any fixes**

Write the outcome in `host/keybeacon-widget/README.md` under "Verified on" (date, Plasma version, keyboard name), then:

```bash
git add -A host/keybeacon-widget
git commit -m "docs(host): record acceptance result"
```

---

## Self-Review Notes

- **Spec coverage:** firmware (Task 1), decoders/topology (Task 2), discovery (Task 3), link/probe (Task 4), D-Bus surface (Task 5), widget incl. config and offline state (Task 6), install/uninstall (Task 7), acceptance incl. per-half battery, link context and idle traffic (Task 8).
- **Review Focus:** #1 Task 3 + Task 8.5; #2 Task 4 (`test_reads_status_before_subscribing`); #3 Task 2 (`*_length_rules`) + Task 4 (`test_malformed_notification_keeps_previous_state`); #4 Task 2 (`test_battery_invalid_values_are_unknown`) + Task 5 (`test_properties_offline_are_unknown_not_zero`); #5 Task 4 (`test_notification_burst_last_state_wins`) + Task 8.
