"""Entry point: `keybeacon-daemon` (session-bus service) and `--probe`."""

from __future__ import annotations

import argparse
import asyncio
import logging

from .link import KeyboardLink
from .kbp import KbpState

logger = logging.getLogger("keybeacon")


def _probe_line(state: KbpState | None) -> str:
    if state is None:
        return 'layer=- name="offline"'
    physical = state.physical
    left = physical.battery_left if physical else -1
    right = physical.battery_right if physical else -1
    return (
        f'layer={state.status.layer_index} name="{state.status.display_name()}" '
        f"mods=0x{state.status.mods:02x} left={left} right={right} "
        f"link={state.link_context}"
    )


async def _probe(central_side: str, address: str | None) -> None:
    link = KeyboardLink(address, central_side, lambda state: print(_probe_line(state), flush=True))
    await link.run()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="keybeacon-daemon")
    parser.add_argument("--probe", action="store_true", help="print decoded state to stdout")
    parser.add_argument("--address", help="BLE address, when discovery is not desired")
    parser.add_argument("--central-side", choices=("left", "right"), default="right")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=getattr(logging, str(args.log_level).upper(), logging.INFO),
        format="%(levelname)s %(name)s: %(message)s",
    )

    if args.probe:
        try:
            asyncio.run(_probe(args.central_side, args.address))
        except KeyboardInterrupt:
            pass
        return 0

    from .service import run_service

    try:
        asyncio.run(run_service(args.central_side, args.address))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
