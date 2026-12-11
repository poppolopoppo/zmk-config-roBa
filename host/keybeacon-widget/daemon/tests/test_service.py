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


def test_start_service_publishes_offline_state():
    import asyncio

    from dbus_fast import RequestNameReply

    from keybeacon_daemon.service import start_service

    class FakeBus:
        def __init__(self):
            self.exported = []

        def export(self, path, obj):
            self.exported.append(path)

        async def request_name(self, name):
            return RequestNameReply.PRIMARY_OWNER

    svc = KeyBeaconService()
    svc.update(STATE)
    assert svc.snapshot()["Connected"] is True

    asyncio.run(start_service(FakeBus(), svc))
    assert svc.snapshot()["Connected"] is False
    assert svc.snapshot()["LayerName"] == ""
