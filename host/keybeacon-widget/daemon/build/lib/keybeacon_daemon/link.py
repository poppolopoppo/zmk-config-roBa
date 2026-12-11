"""BLE link to a KeyBeacon keyboard over BlueZ/bleak."""

from __future__ import annotations

import asyncio
import logging
from typing import Callable

from bleak import BleakClient
from bleak.exc import BleakCharacteristicNotFoundError, BleakError

from .discovery import find_keyboard_on_bus
from .kbp import KbpState, MalformedFrame, build_state

logger = logging.getLogger(__name__)

AA1 = "aa440aa1-f5ed-4c48-84a1-8062d20d3d55"
AA2 = "aa440aa2-f5ed-4c48-84a1-8062d20d3d55"
AA3 = "aa440aa3-f5ed-4c48-84a1-8062d20d3d55"
AA4 = "aa440aa4-f5ed-4c48-84a1-8062d20d3d55"

StateHandler = Callable[[KbpState], None]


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
    """Read the current state and subscribe to updates on an open BLE client."""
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

    def on_status(_characteristic, data: bytearray) -> None:
        raw["status"] = bytes(data)
        emit()

    def on_conn(_characteristic, data: bytearray) -> None:
        raw["conn"] = bytes(data)
        emit()

    def on_battery(_characteristic, data: bytearray) -> None:
        raw["battery"] = bytes(data)
        emit()

    await client.start_notify(AA1, on_status)
    if raw["conn"] is not None:
        await _notify_optional(client, AA2, on_conn)
    if raw["battery"] is not None:
        await _notify_optional(client, AA3, on_battery)

    return current()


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
            try:
                address, name = await self._resolve()
                if not address:
                    logger.info("no KBP keyboard found; retrying in %.0fs", self.poll_s)
                    await asyncio.sleep(self.poll_s)
                    continue

                if name and self.on_device_name:
                    self.on_device_name(name)

                disconnected = asyncio.Event()

                def on_disconnect(_client) -> None:
                    disconnected.set()

                async with BleakClient(address, disconnected_callback=on_disconnect) as client:
                    delay = 1.0
                    logger.info("connected to %s", address)
                    await open_keyboard(client, self.central_side, self.on_state)
                    await disconnected.wait()
                    logger.info("disconnected from %s", address)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("keyboard link failed; retrying in %.0fs", delay)
                await asyncio.sleep(delay)
                delay = min(delay * 2.0, 10.0)
