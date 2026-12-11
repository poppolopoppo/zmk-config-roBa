"""Find the connected KBP keyboard through BlueZ's object tree.

A connected BLE keyboard stops advertising, so it is found by inspecting the
BlueZ objects of already-connected devices (KBP §2). Device1.UUIDs is
advertising/SDP-derived, so the authoritative predicate is the GATT service
object exposed by BlueZ after service discovery.
"""

from __future__ import annotations

from typing import Any

from dbus_fast import BusType, Message, MessageType
from dbus_fast.aio import MessageBus
from dbus_fast.signature import Variant

KBP_SERVICE_UUID = "aa440aa0-f5ed-4c48-84a1-8062d20d3d55"

Objects = dict[str, dict[str, dict[str, Any]]]


def _value(value: Any) -> Any:
    """Unwrap dbus-fast Variants (GetManagedObjects returns a{oa{sa{sv}}})."""
    return value.value if isinstance(value, Variant) else value


def _candidates(objects: Objects, service_uuid: str) -> list[tuple[str, str]]:
    wanted = service_uuid.lower()
    found: list[tuple[str, str]] = []

    for path, interfaces in objects.items():
        device = interfaces.get("org.bluez.Device1")
        if not device:
            continue
        if not _value(device.get("Connected")) or not _value(device.get("ServicesResolved")):
            continue

        prefix = path + "/"
        for other_path, other in objects.items():
            if not other_path.startswith(prefix):
                continue
            service = other.get("org.bluez.GattService1")
            if service and str(_value(service.get("UUID", ""))).lower() == wanted:
                address = _value(device.get("Address"))
                if address:
                    name = _value(device.get("Name")) or _value(device.get("Alias")) or ""
                    found.append((str(address), str(name)))
                break

    found.sort(key=lambda item: item[0])
    return found


def find_keyboard_with_name(
    objects: Objects, service_uuid: str = KBP_SERVICE_UUID
) -> tuple[str, str] | None:
    candidates = _candidates(objects, service_uuid)
    return candidates[0] if candidates else None


def find_keyboard(objects: Objects, service_uuid: str = KBP_SERVICE_UUID) -> str | None:
    found = find_keyboard_with_name(objects, service_uuid)
    return found[0] if found else None


async def find_keyboard_on_bus() -> tuple[str, str] | None:
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    try:
        reply = await bus.call(
            Message(
                destination="org.bluez",
                path="/",
                interface="org.freedesktop.DBus.ObjectManager",
                member="GetManagedObjects",
            )
        )
        if reply.message_type == MessageType.ERROR:
            return None
        return find_keyboard_with_name(reply.body[0])
    finally:
        bus.disconnect()
