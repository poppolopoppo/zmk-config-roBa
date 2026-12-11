"""Session-bus service that publishes KBP state for the Plasma widget."""

from __future__ import annotations

import logging

from dbus_fast import BusType, RequestNameReply
from dbus_fast.aio import MessageBus
from dbus_fast.service import PropertyAccess, ServiceInterface, dbus_property, signal

from .kbp import KbpState
from .link import KeyboardLink

logger = logging.getLogger(__name__)

SERVICE = "org.bek.KeyBeacon"
PATH = "/org/bek/KeyBeacon"
IFACE = "org.bek.KeyBeacon"


def properties_for(state: KbpState | None) -> dict[str, object]:
    if state is None:
        return {
            "Connected": False,
            "DeviceName": "",
            "LayerIndex": 0,
            "LayerName": "",
            "Mods": 0,
            "Shift": False,
            "Ctrl": False,
            "Alt": False,
            "Gui": False,
            "BatteryLeft": -1,
            "BatteryRight": -1,
            "ChargingLeft": False,
            "ChargingRight": False,
            "Profile": 0,
            "ProfileMax": 0,
            "ProfileOpen": False,
            "ThisHostSlot": 0,
            "LinkContext": "unknown",
            "Output": "unknown",
            "SplitLeftOnline": False,
            "SplitRightOnline": False,
            "Capabilities": 0,
        }

    connectivity = state.connectivity
    physical = state.physical
    modifiers = state.modifiers

    return {
        "Connected": True,
        "DeviceName": "",
        "LayerIndex": state.status.layer_index,
        "LayerName": state.status.layer_name,
        "Mods": state.status.mods,
        "Shift": modifiers.shift,
        "Ctrl": modifiers.ctrl,
        "Alt": modifiers.alt,
        "Gui": modifiers.gui,
        "BatteryLeft": physical.battery_left if physical else -1,
        "BatteryRight": physical.battery_right if physical else -1,
        "ChargingLeft": physical.left_charging if physical else False,
        "ChargingRight": physical.right_charging if physical else False,
        "Profile": connectivity.profile_index if connectivity else 0,
        "ProfileMax": connectivity.profile_max if connectivity else 0,
        "ProfileOpen": connectivity.profile_open if connectivity else False,
        "ThisHostSlot": state.this_host_slot,
        "LinkContext": state.link_context,
        "Output": connectivity.output if connectivity else "unknown",
        "SplitLeftOnline": physical.left_online if physical else False,
        "SplitRightOnline": physical.right_online if physical else False,
        "Capabilities": connectivity.capabilities if connectivity else 0,
    }


class KeyBeaconService(ServiceInterface):
    def __init__(self, device_name: str = "") -> None:
        super().__init__(IFACE)
        self._device_name = device_name
        self._exported = False
        self._props = properties_for(None)
        self._props["DeviceName"] = device_name

    # --- local API -------------------------------------------------------
    def snapshot(self) -> dict[str, object]:
        return dict(self._props)

    def update(self, state: KbpState | None) -> None:
        new = properties_for(state)
        new["DeviceName"] = self._device_name
        changed = {key: value for key, value in new.items() if self._props.get(key) != value}
        self._props.update(new)
        self._publish(changed)

    def set_device_name(self, name: str) -> None:
        if not name or name == self._device_name:
            return
        self._device_name = name
        self._props["DeviceName"] = name
        self._publish({"DeviceName": name})

    def _publish(self, changed: dict[str, object]) -> None:
        if not changed:
            return
        if self._exported:
            self.emit_properties_changed(changed)
            self.StateChanged()

    async def export(self, bus: MessageBus) -> None:
        bus.export(PATH, self)
        reply = await bus.request_name(SERVICE)
        if reply != RequestNameReply.PRIMARY_OWNER:
            raise RuntimeError(f"{SERVICE} is already owned by another process")
        self._exported = True

    async def unexport(self, bus: MessageBus) -> None:
        self._exported = False
        bus.unexport(PATH, self)
        await bus.release_name(SERVICE)

    # --- D-Bus properties ------------------------------------------------
    @dbus_property(access=PropertyAccess.READ)
    def Connected(self) -> "b":
        return bool(self._props["Connected"])

    @dbus_property(access=PropertyAccess.READ)
    def DeviceName(self) -> "s":
        return str(self._props["DeviceName"])

    @dbus_property(access=PropertyAccess.READ)
    def LayerIndex(self) -> "u":
        return int(self._props["LayerIndex"])

    @dbus_property(access=PropertyAccess.READ)
    def LayerName(self) -> "s":
        return str(self._props["LayerName"])

    @dbus_property(access=PropertyAccess.READ)
    def Mods(self) -> "u":
        return int(self._props["Mods"])

    @dbus_property(access=PropertyAccess.READ)
    def Shift(self) -> "b":
        return bool(self._props["Shift"])

    @dbus_property(access=PropertyAccess.READ)
    def Ctrl(self) -> "b":
        return bool(self._props["Ctrl"])

    @dbus_property(access=PropertyAccess.READ)
    def Alt(self) -> "b":
        return bool(self._props["Alt"])

    @dbus_property(access=PropertyAccess.READ)
    def Gui(self) -> "b":
        return bool(self._props["Gui"])

    @dbus_property(access=PropertyAccess.READ)
    def BatteryLeft(self) -> "i":
        return int(self._props["BatteryLeft"])

    @dbus_property(access=PropertyAccess.READ)
    def BatteryRight(self) -> "i":
        return int(self._props["BatteryRight"])

    @dbus_property(access=PropertyAccess.READ)
    def ChargingLeft(self) -> "b":
        return bool(self._props["ChargingLeft"])

    @dbus_property(access=PropertyAccess.READ)
    def ChargingRight(self) -> "b":
        return bool(self._props["ChargingRight"])

    @dbus_property(access=PropertyAccess.READ)
    def Profile(self) -> "u":
        return int(self._props["Profile"])

    @dbus_property(access=PropertyAccess.READ)
    def ProfileMax(self) -> "u":
        return int(self._props["ProfileMax"])

    @dbus_property(access=PropertyAccess.READ)
    def ProfileOpen(self) -> "b":
        return bool(self._props["ProfileOpen"])

    @dbus_property(access=PropertyAccess.READ)
    def ThisHostSlot(self) -> "u":
        return int(self._props["ThisHostSlot"])

    @dbus_property(access=PropertyAccess.READ)
    def LinkContext(self) -> "s":
        return str(self._props["LinkContext"])

    @dbus_property(access=PropertyAccess.READ)
    def Output(self) -> "s":
        return str(self._props["Output"])

    @dbus_property(access=PropertyAccess.READ)
    def SplitLeftOnline(self) -> "b":
        return bool(self._props["SplitLeftOnline"])

    @dbus_property(access=PropertyAccess.READ)
    def SplitRightOnline(self) -> "b":
        return bool(self._props["SplitRightOnline"])

    @dbus_property(access=PropertyAccess.READ)
    def Capabilities(self) -> "u":
        return int(self._props["Capabilities"])

    @signal()
    def StateChanged(self) -> "":
        return []


async def start_service(bus: MessageBus, service: KeyBeaconService) -> None:
    """Export the service and publish an authoritative offline snapshot."""
    await service.export(bus)
    service.update(None)


async def run_service(central_side: str, address: str | None) -> None:
    bus = await MessageBus(bus_type=BusType.SESSION).connect()
    service = KeyBeaconService()
    await start_service(bus, service)
    logger.info("exported %s on the session bus", SERVICE)

    link = KeyboardLink(
        address,
        central_side,
        on_state=service.update,
        on_device_name=service.set_device_name,
    )
    try:
        await link.run()
    finally:
        await service.unexport(bus)
