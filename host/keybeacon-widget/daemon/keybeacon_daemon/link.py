"""BLE link to a KeyBeacon keyboard through BlueZ's D-Bus GATT API.

bleak's `BleakClient.connect()` cannot attach to a device that BlueZ already
holds as a connected HID peripheral (it waits forever), so this module talks to
the GATT characteristics that BlueZ already exposes for the connected device.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable

from bleak.exc import BleakCharacteristicNotFoundError, BleakError
from dbus_fast import BusType, Message, MessageType
from dbus_fast.aio import MessageBus
from dbus_fast.signature import Variant

from .discovery import find_keyboard_on_bus
from .kbp import KbpState, MalformedFrame, build_state

logger = logging.getLogger(__name__)

AA0 = "aa440aa0-f5ed-4c48-84a1-8062d20d3d55"
AA1 = "aa440aa1-f5ed-4c48-84a1-8062d20d3d55"
AA2 = "aa440aa2-f5ed-4c48-84a1-8062d20d3d55"
AA3 = "aa440aa3-f5ed-4c48-84a1-8062d20d3d55"
AA4 = "aa440aa4-f5ed-4c48-84a1-8062d20d3d55"

StateHandler = Callable[[KbpState | None], None]


def _value(value: Any) -> Any:
    return value.value if isinstance(value, Variant) else value


def characteristic_paths(
    objects: dict[str, dict[str, dict[str, Any]]],
    address: str,
    service_uuid: str = AA0,
) -> dict[str, str]:
    """Return `{characteristic uuid: dbus path}` for one KBP service."""
    device_path = None
    for path, interfaces in objects.items():
        device = interfaces.get("org.bluez.Device1")
        if device and str(_value(device.get("Address"))) == address:
            device_path = path
            break
    if device_path is None:
        return {}

    services = {
        path
        for path, interfaces in objects.items()
        if path.startswith(device_path + "/")
        and str(_value(interfaces.get("org.bluez.GattService1", {}).get("UUID", ""))).lower()
        == service_uuid.lower()
    }

    paths: dict[str, str] = {}
    for path, interfaces in objects.items():
        char = interfaces.get("org.bluez.GattCharacteristic1")
        if not char or _value(char.get("Service")) not in services:
            continue
        uuid = str(_value(char.get("UUID", ""))).lower()
        if uuid:
            paths[uuid] = path
    return paths


def _is_not_found(exc: BleakError) -> bool:
    text = str(exc).lower()
    return "not found" in text or "does not exist" in text or "not supported" in text


async def _read_optional(client, uuid: str) -> bytes | None:
    try:
        return bytes(await client.read_gatt_char(uuid))
    except BleakCharacteristicNotFoundError:
        return None
    except BleakError as exc:
        if _is_not_found(exc):
            return None
        raise


async def _notify_optional(client, uuid: str, callback) -> bool:
    try:
        await client.start_notify(uuid, callback)
        return True
    except BleakCharacteristicNotFoundError:
        return False
    except BleakError as exc:
        if _is_not_found(exc):
            return False
        raise


async def open_keyboard(
    client,
    central_side: str,
    on_state: StateHandler | None = None,
) -> KbpState:
    """Read the current state and subscribe to updates on an open GATT client."""
    raw: dict[str, bytes | None] = {
        "status": bytes(await client.read_gatt_char(AA1)),
        "conn": await _read_optional(client, AA2),
        "battery": await _read_optional(client, AA3),
        "slot": await _read_optional(client, AA4),
    }

    def current() -> KbpState:
        return build_state(
            raw["status"], raw["conn"], raw["battery"], raw["slot"], central_side
        )

    def emit() -> None:
        if on_state is None:
            return
        try:
            on_state(current())
        except MalformedFrame as exc:
            logger.debug("dropping malformed frame: %s", exc)

    def on_status(_characteristic, data) -> None:
        raw["status"] = bytes(data)
        emit()

    def on_conn(_characteristic, data) -> None:
        raw["conn"] = bytes(data)
        emit()

    def on_battery(_characteristic, data) -> None:
        raw["battery"] = bytes(data)
        emit()

    await client.start_notify(AA1, on_status)
    if raw["conn"] is not None:
        await _notify_optional(client, AA2, on_conn)
    if raw["battery"] is not None:
        await _notify_optional(client, AA3, on_battery)

    return current()


class BlueZGattClient:
    """Minimal GATT client over the BlueZ objects of an already-connected device."""

    def __init__(self, address: str) -> None:
        self.address = address
        self._bus: MessageBus | None = None
        self._device_path: str | None = None
        self._chars: dict[str, str] = {}
        self._notify: dict[str, Callable[[str, bytes], None]] = {}
        self._disconnected = asyncio.Event()

    # --- plumbing --------------------------------------------------------
    async def _call(self, path: str, interface: str, member: str, signature=None, body=None):
        message = Message(
            destination="org.bluez", path=path, interface=interface, member=member
        )
        if signature is not None:
            message.signature = signature
            message.body = body or []
        reply = await self._bus.call(message)
        if reply.message_type == MessageType.ERROR:
            raise BleakError(f"{member} failed: {reply.error_name} {reply.body}")
        return reply

    async def _objects(self) -> dict:
        reply = await self._call(
            "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"
        )
        return reply.body[0]

    def _on_message(self, message) -> bool:
        if message.message_type != MessageType.SIGNAL:
            return False

        if (
            message.member == "InterfacesRemoved"
            and message.interface == "org.freedesktop.DBus.ObjectManager"
        ):
            removed = message.body[0] if message.body else []
            if self._device_path is not None and self._device_path in removed:
                self._disconnected.set()
            return False

        if message.member != "PropertiesChanged" or message.path is None:
            return False
        interface, changed = message.body[0], message.body[1]

        if message.path == self._device_path and interface == "org.bluez.Device1":
            if "Connected" in changed and not _value(changed["Connected"]):
                self._disconnected.set()
        elif interface == "org.bluez.GattCharacteristic1" and message.path in self._notify:
            if "Value" in changed:
                callback = self._notify[message.path]
                try:
                    callback(message.path, bytes(_value(changed["Value"])))
                except Exception:  # never let a callback kill the bus handler
                    logger.exception("notification handler failed")
        return False

    async def _add_match_rule(self) -> None:
        rules = (
            "type='signal',interface='org.freedesktop.DBus.Properties',"
            "member='PropertiesChanged'",
            "type='signal',interface='org.freedesktop.DBus.ObjectManager',"
            "member='InterfacesRemoved'",
        )
        for rule in rules:
            reply = await self._bus.call(
                Message(
                    destination="org.freedesktop.DBus",
                    path="/org/freedesktop/DBus",
                    interface="org.freedesktop.DBus",
                    member="AddMatch",
                    signature="s",
                    body=[rule],
                )
            )
            if reply.message_type == MessageType.ERROR:
                raise BleakError(f"AddMatch failed: {reply.error_name}")

    async def connect(self, timeout_s: float = 10.0) -> None:
        self._bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        self._bus.add_message_handler(self._on_message)
        await self._add_match_rule()

        deadline = asyncio.get_running_loop().time() + timeout_s
        try:
            while True:
                objects = await self._objects()
                self._device_path = next(
                    (
                        path
                        for path, interfaces in objects.items()
                        if interfaces.get("org.bluez.Device1")
                        and str(_value(interfaces["org.bluez.Device1"].get("Address")))
                        == self.address
                    ),
                    None,
                )
                if self._device_path is None:
                    raise BleakError(f"device {self.address} not found in BlueZ")

                device = objects[self._device_path]["org.bluez.Device1"]
                connected = bool(_value(device.get("Connected")))
                resolved = bool(_value(device.get("ServicesResolved")))

                if not connected:
                    try:
                        await self._call(
                            self._device_path, "org.bluez.Device1", "Connect"
                        )
                    except BleakError as exc:
                        logger.debug("Connect request: %s", exc)

                if connected and resolved:
                    self._chars = characteristic_paths(objects, self.address)
                    if self._chars:
                        return

                if asyncio.get_running_loop().time() >= deadline:
                    raise BleakError(
                        f"{self.address}: GATT services not resolved "
                        f"(connected={connected}, resolved={resolved}, "
                        f"chars={len(self._chars)})"
                    )
                await asyncio.sleep(0.2)
        except BaseException:
            await self.disconnect()
            raise

    async def disconnect(self) -> None:
        for path in list(self._notify):
            try:
                await self._call(path, "org.bluez.GattCharacteristic1", "StopNotify")
            except Exception:
                pass
        self._notify.clear()
        if self._bus is not None:
            self._bus.disconnect()
            self._bus = None

    # --- GATT client surface (same shape as bleak) -----------------------
    async def read_gatt_char(self, uuid: str) -> bytes:
        path = self._chars.get(uuid.lower())
        if path is None:
            raise BleakCharacteristicNotFoundError(uuid)
        reply = await self._call(
            path, "org.bluez.GattCharacteristic1", "ReadValue", "a{sv}", [{}]
        )
        return bytes(_value(reply.body[0]))

    async def start_notify(self, uuid: str, callback) -> None:
        path = self._chars.get(uuid.lower())
        if path is None:
            raise BleakCharacteristicNotFoundError(uuid)
        await self._call(path, "org.bluez.GattCharacteristic1", "StartNotify")
        self._notify[path] = callback

    async def wait_disconnected(self, check_s: float = 5.0) -> None:
        """Wait until the device disconnects, disappears, or the bus dies."""
        while True:
            try:
                await asyncio.wait_for(self._disconnected.wait(), timeout=check_s)
                return
            except asyncio.TimeoutError:
                if not await self._still_connected():
                    return

    async def _still_connected(self) -> bool:
        if self._bus is None or self._device_path is None:
            return False
        try:
            reply = await asyncio.wait_for(
                self._call(
                    self._device_path,
                    "org.freedesktop.DBus.Properties",
                    "Get",
                    "ss",
                    ["org.bluez.Device1", "Connected"],
                ),
                timeout=5.0,
            )
        except Exception:
            return False
        return bool(_value(reply.body[0]))


class KeyboardLink:
    """Reconnecting BLE link that reports every decoded state."""

    def __init__(
        self,
        address: str | None,
        central_side: str,
        on_state: StateHandler,
        on_device_name: Callable[[str], None] | None = None,
        poll_s: float = 5.0,
    ) -> None:
        self.address = address
        self.central_side = central_side
        self.on_state = on_state
        self.on_device_name = on_device_name
        self.poll_s = poll_s

    async def _resolve(self) -> tuple[str | None, str | None]:
        if self.address:
            return self.address, None
        found = await find_keyboard_on_bus()
        return found if found else (None, None)

    async def run(self) -> None:
        delay = 1.0
        while True:
            client = None
            published = False
            try:
                address, name = await self._resolve()
                if not address:
                    logger.info("no KBP keyboard found; retrying in %.0fs", self.poll_s)
                    await asyncio.sleep(self.poll_s)
                    continue

                if name and self.on_device_name:
                    self.on_device_name(name)

                client = BlueZGattClient(address)
                await client.connect()
                delay = 1.0
                logger.info("connected to %s", address)
                state = await open_keyboard(client, self.central_side, self.on_state)
                self.on_state(state)
                published = True
                await client.wait_disconnected()
                logger.info("disconnected from %s", address)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("keyboard link failed; retrying in %.0fs", delay)
                await asyncio.sleep(delay)
                delay = min(delay * 2.0, 10.0)
            finally:
                if client is not None:
                    await client.disconnect()
                if published:
                    self.on_state(None)
