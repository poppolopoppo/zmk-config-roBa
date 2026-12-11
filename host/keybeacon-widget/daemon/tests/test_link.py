import asyncio

import pytest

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


def test_characteristic_paths_maps_kbp_characteristics():
    from dbus_fast.signature import Variant

    from keybeacon_daemon.link import AA0, characteristic_paths

    dev = "/org/bluez/hci0/dev_AA_BB"
    svc = dev + "/service0035"
    hid = dev + "/service0022"
    objs = {
        dev: {
            "org.bluez.Device1": {
                "Address": Variant("s", "AA:BB"),
                "Connected": Variant("b", True),
                "ServicesResolved": Variant("b", True),
            }
        },
        svc: {"org.bluez.GattService1": {"UUID": Variant("s", AA0)}},
        svc + "/char0036": {
            "org.bluez.GattCharacteristic1": {
                "UUID": Variant("s", AA1),
                "Service": Variant("o", svc),
            }
        },
        hid: {"org.bluez.GattService1": {"UUID": Variant("s", "00001812-0000-1000-8000-00805f9b34fb")}},
        hid + "/char0027": {
            "org.bluez.GattCharacteristic1": {
                "UUID": Variant("s", "00002a4d-0000-1000-8000-00805f9b34fb"),
                "Service": Variant("o", hid),
            }
        },
    }

    paths = characteristic_paths(objs, "AA:BB")
    assert paths[AA1] == svc + "/char0036"
    assert len(paths) == 1


# --- KeyboardLink run loop: offline publication and loss detection ---------

CONN = bytes([0x7F, 0x03, 0x82, 0x05, 0x03, 0x02, 0x03])


def _fake_gatt(linkmod, disconnect_immediately=True):
    class FakeGatt:
        def __init__(self, address):
            self.address = address

        async def connect(self):
            pass

        async def disconnect(self):
            pass

        async def read_gatt_char(self, uuid):
            return {AA1: b"\x00\x00BASE", AA2: CONN, AA3: b"\x5c\x37", AA4: b"\x02"}[uuid]

        async def start_notify(self, uuid, callback):
            pass

        async def wait_disconnected(self):
            return

    return FakeGatt


def test_run_publishes_offline_when_link_is_lost(monkeypatch):
    from keybeacon_daemon import link as linkmod
    from keybeacon_daemon.kbp import KbpState

    monkeypatch.setattr(linkmod, "BlueZGattClient", _fake_gatt(linkmod))
    calls = {"n": 0}

    async def discovery():
        calls["n"] += 1
        return ("AA:BB:CC:DD:EE:FF", "pOpPolLoPpoBa") if calls["n"] == 1 else None

    monkeypatch.setattr(linkmod, "find_keyboard_on_bus", discovery)

    seen = []
    link = linkmod.KeyboardLink(None, "right", seen.append, poll_s=0.01)

    async def one_cycle():
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(link.run(), timeout=0.2)

    asyncio.run(one_cycle())

    assert isinstance(seen[0], KbpState)
    assert seen[0].status.display_name() == "BASE"
    assert seen[1:] == [None], "exactly one offline snapshot after the first loss"


def test_run_stays_silent_while_no_keyboard_is_present(monkeypatch):
    from keybeacon_daemon import link as linkmod

    async def discovery():
        return None

    monkeypatch.setattr(linkmod, "find_keyboard_on_bus", discovery)

    seen = []
    link = linkmod.KeyboardLink(None, "right", seen.append, poll_s=0.01)

    async def one_cycle():
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(link.run(), timeout=0.1)

    asyncio.run(one_cycle())
    assert seen == []


def test_wait_disconnected_returns_when_device_disappears(monkeypatch):
    from bleak.exc import BleakError

    from keybeacon_daemon.link import BlueZGattClient

    client = BlueZGattClient("AA:BB")

    async def gone(*args, **kwargs):
        raise BleakError("device removed")

    monkeypatch.setattr(client, "_call", gone)

    async def check():
        await asyncio.wait_for(client.wait_disconnected(check_s=0.01), timeout=1.0)

    asyncio.run(check())
