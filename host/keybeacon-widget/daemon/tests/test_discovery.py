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


def test_unwraps_dbus_variant_values():
    from dbus_fast.signature import Variant

    o = objects()
    device = o[DEV]["org.bluez.Device1"]
    for key, value in list(device.items()):
        device[key] = Variant("b" if isinstance(value, bool) else "s", value)
    service = o[DEV + "/service0030"]["org.bluez.GattService1"]
    service["UUID"] = Variant("s", service["UUID"])

    assert find_keyboard(o) == "AA:BB:CC:DD:EE:FF"
