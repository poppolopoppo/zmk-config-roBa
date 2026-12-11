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
