"""The heating and cooling schedule of an Intelligent Room Controller V2.

Loxone keeps it in a subcontrol of the type ``IRCV2Daytimer``. Its entries
arrive as a daytimer table, its operating modes ("Monday", "Holiday", ...) and
the one that applies now as ordinary states. This module only reads them.
"""

from __future__ import annotations

import re
from typing import Any

DAYTIMER_TYPE = "IRCV2Daytimer"
MINUTES_PER_DAY = 24 * 60

# Temperature mode of an entry, named as in ``loxone.set_temperature_mode``.
_TEMPERATURE_MODES = {0: "eco", 1: "comfort", 2: "building_protection"}
# Bits of an entry with a temperature of its own. The temperature follows in
# the next 16 bits, signed, in tenths of a degree: 57648 (0xE130) is 22.5
# degrees, heating only.
_CUSTOM = 0x10
_HEATING = 0x20
_COOLING = 0x40

# The Miniserver writes the quotes as \", and its special modes have negative ids.
_MODE_LIST_ENTRY = re.compile(r'(\d+):mode=(-?\d+);name=\\?"([^"\\]*)\\?"')


def daytimer_states(control: dict[str, Any]) -> dict[str, str]:
    """State uuids of the schedule of a room controller, empty if it has none."""
    for sub in (control.get("subControls") or {}).values():
        if sub.get("type") == DAYTIMER_TYPE:
            return dict(sub.get("states") or {})
    return {}


def parse_mode_list(raw: Any) -> list[dict[str, Any]]:
    """Operating modes by priority, from ``0:mode=0;name="Holiday",1:mode=...``."""
    if not isinstance(raw, str):
        return []
    found = sorted(
        (int(index), int(mode), name) for index, mode, name in _MODE_LIST_ENTRY.findall(raw)
    )
    return [{"id": mode, "name": name} for _, mode, name in found]


def decode_value(value: float) -> dict[str, Any]:
    """The temperature mode of an entry, or the temperature it sets itself."""
    number = int(value) & 0xFFFFFFFF
    if number & _CUSTOM:
        tenths = (number >> 8) & 0xFFFF
        if tenths >= 0x8000:
            tenths -= 0x10000
        return {
            "temperature_mode": "fixed",
            "temperature": tenths / 10,
            "heating": bool(number & _HEATING),
            "cooling": bool(number & _COOLING),
        }
    return {"temperature_mode": _TEMPERATURE_MODES.get(number & 0xFF)}


def build_schedule(table: Any, mode_list: Any, active_mode: Any) -> dict[str, Any] | None:
    """The ``schedule`` attribute, or None before the Miniserver has sent one.

    ``from`` and ``to`` are minutes since midnight. Outside the entries of an
    operating mode, ``default`` applies.
    """
    if not isinstance(table, dict) or not isinstance(table.get("entries"), list):
        return None
    entries = [
        {
            "mode": entry["mode"],
            "from": max(entry["from"], 0),
            "to": min(entry["to"], MINUTES_PER_DAY),
            **decode_value(entry["value"]),
            # Only applies once presence is detected.
            **({"need_activate": True} if entry.get("need_activate") else {}),
        }
        for entry in table["entries"]
    ]
    return {
        "active_mode": int(active_mode) if isinstance(active_mode, (int, float)) else None,
        "modes": parse_mode_list(mode_list),
        "default": decode_value(table.get("default_value", 0)),
        "entries": sorted(entries, key=lambda e: (e["mode"], e["from"])),
    }
