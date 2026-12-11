"""Pure decoders for the KeyBeacon KBP wire format.

Wire definitions: https://github.com/ykiewang/keybeacon/blob/main/protocol/README.md
AA1: layer_index u8, mods u8, layer_name utf-8 (KBP 1.0)
AA2: connectivity, 7 bytes (KBP 1.1)
AA3: battery, 1 byte (integer) or 2 bytes (split) (KBP 1.1)
AA4: per-connection host profile slot, 1 byte (KBP 1.2)
"""

from __future__ import annotations

from dataclasses import dataclass


class MalformedFrame(ValueError):
    """A characteristic payload that violates the KBP length/encoding rules."""


@dataclass(frozen=True)
class Status:
    layer_index: int
    mods: int
    layer_name: str

    def display_name(self) -> str:
        return self.layer_name or f"L{self.layer_index}"


@dataclass(frozen=True)
class Modifiers:
    shift: bool
    ctrl: bool
    alt: bool
    gui: bool


@dataclass(frozen=True)
class Connectivity:
    is_split: bool
    host_connected: bool
    has_profile: bool
    profile_index: int
    profile_open: bool
    profile_max: int
    split_central_online: bool
    split_peripheral_online: bool
    output: str
    left_charging: bool
    right_charging: bool
    capabilities: int


@dataclass(frozen=True)
class Battery:
    is_split: bool
    central: int
    peripheral: int


@dataclass(frozen=True)
class Physical:
    is_split: bool
    battery_left: int
    battery_right: int
    left_online: bool
    right_online: bool
    left_charging: bool
    right_charging: bool


@dataclass(frozen=True)
class KbpState:
    status: Status
    modifiers: Modifiers
    connectivity: Connectivity | None
    physical: Physical | None
    this_host_slot: int
    link_context: str


_OUTPUTS = {0: "unknown", 1: "usb", 2: "ble"}


def _percent(value: int) -> int:
    return value if 0 <= value <= 100 else -1


def decode_status(payload: bytes) -> Status:
    if len(payload) < 2:
        raise MalformedFrame(f"status payload too short: {len(payload)}")
    return Status(
        layer_index=payload[0],
        mods=payload[1],
        layer_name=payload[2:].decode("utf-8", errors="ignore"),
    )


def decode_modifiers(mods: int) -> Modifiers:
    return Modifiers(
        shift=bool(mods & 0x22),
        ctrl=bool(mods & 0x11),
        alt=bool(mods & 0x44),
        gui=bool(mods & 0x88),
    )


def decode_connectivity(payload: bytes) -> Connectivity:
    if len(payload) < 7:
        raise MalformedFrame(f"connectivity payload too short: {len(payload)}")

    caps = payload[0]
    is_split = bool(caps & 0x01)
    has_host = bool(caps & 0x02)
    has_profile = bool(caps & 0x04)
    has_split_link = bool(caps & 0x08) and is_split
    has_output = bool(caps & 0x10)
    has_left_charging = bool(caps & 0x20)
    has_right_charging = bool(caps & 0x40) and is_split and has_left_charging

    profile_index = payload[2] & 0x7F if has_profile else 0
    profile_open = bool(payload[2] & 0x80) if has_profile else False
    profile_max = payload[3] if has_profile else 0
    if has_profile and profile_max and profile_index > profile_max:
        profile_index = profile_max

    split = payload[4] if has_split_link else 0
    charging = payload[6]

    return Connectivity(
        is_split=is_split,
        host_connected=bool(payload[1] & 0x01) if has_host else False,
        has_profile=has_profile,
        profile_index=profile_index,
        profile_open=profile_open,
        profile_max=profile_max,
        split_central_online=bool(split & 0x01),
        split_peripheral_online=bool(split & 0x02),
        output=_OUTPUTS.get(payload[5], "unknown") if has_output else "unknown",
        left_charging=bool(charging & 0x01) if has_left_charging else False,
        right_charging=bool(charging & 0x02) if has_right_charging else False,
        capabilities=caps,
    )


def decode_battery(payload: bytes, is_split: bool) -> Battery:
    expected = 2 if is_split else 1
    if len(payload) != expected:
        raise MalformedFrame(
            f"battery payload length {len(payload)} != {expected} (is_split={is_split})"
        )
    if is_split:
        return Battery(is_split=True, central=_percent(payload[0]), peripheral=_percent(payload[1]))
    return Battery(is_split=False, central=_percent(payload[0]), peripheral=-1)


def decode_host_link(payload: bytes) -> int:
    if len(payload) != 1:
        raise MalformedFrame(f"host-link payload length {len(payload)} != 1")
    return payload[0] & 0x7F


def link_context(this_host_slot: int, active_profile: int) -> str:
    if this_host_slot == 0 or active_profile == 0:
        return "unknown"
    return "here" if this_host_slot == active_profile else "elsewhere"


def to_physical(
    connectivity: Connectivity,
    battery: Battery | None,
    central_side: str,
) -> Physical:
    """Map the module's central/peripheral view onto the physical halves.

    The module assumes the central is the left half; RoBa's central is the right.
    """
    swap = central_side == "right"

    if battery is None:
        battery_left = battery_right = -1
    elif not connectivity.is_split:
        battery_left, battery_right = battery.central, -1
    elif swap:
        battery_left, battery_right = battery.peripheral, battery.central
    else:
        battery_left, battery_right = battery.central, battery.peripheral

    if swap:
        left_online = connectivity.split_peripheral_online
        right_online = connectivity.split_central_online
        left_charging = connectivity.right_charging
        right_charging = connectivity.left_charging
    else:
        left_online = connectivity.split_central_online
        right_online = connectivity.split_peripheral_online
        left_charging = connectivity.left_charging
        right_charging = connectivity.right_charging

    return Physical(
        is_split=connectivity.is_split,
        battery_left=battery_left,
        battery_right=battery_right,
        left_online=left_online,
        right_online=right_online,
        left_charging=left_charging,
        right_charging=right_charging,
    )


def build_state(
    status_payload: bytes,
    conn_payload: bytes | None,
    battery_payload: bytes | None,
    host_link_payload: bytes | None,
    central_side: str,
) -> KbpState:
    status = decode_status(status_payload)
    connectivity = decode_connectivity(conn_payload) if conn_payload is not None else None

    battery = None
    if connectivity is not None and battery_payload is not None:
        try:
            battery = decode_battery(battery_payload, connectivity.is_split)
        except MalformedFrame:
            battery = None

    physical = to_physical(connectivity, battery, central_side) if connectivity is not None else None

    this_host_slot = 0
    if host_link_payload is not None:
        try:
            this_host_slot = decode_host_link(host_link_payload)
        except MalformedFrame:
            this_host_slot = 0

    return KbpState(
        status=status,
        modifiers=decode_modifiers(status.mods),
        connectivity=connectivity,
        physical=physical,
        this_host_slot=this_host_slot,
        link_context=link_context(
            this_host_slot, connectivity.profile_index if connectivity else 0
        ),
    )
