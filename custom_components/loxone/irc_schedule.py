# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""The heating and cooling schedule of an Intelligent Room Controller V2.

Loxone keeps it in a subcontrol of the type ``IRCV2Daytimer``. Its entries
arrive as a daytimer table, its operating modes ("Monday", "Holiday", ...) and
the one that applies now as ordinary states. ``set/{count}/{entry}/{entry}/...``
replaces all entries, so the ones that stay are sent again, exactly as they came.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from typing import Any

import voluptuous as vol

DAYTIMER_TYPE = "IRCV2Daytimer"
MINUTES_PER_DAY = 24 * 60
# The operating modes from Monday to Sunday. They stand after the others.
WEEKDAYS = range(3, 10)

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


def all_modes(structure: dict[str, Any]) -> list[dict[str, Any]]:
    """The operating modes of the Miniserver, a room uses only some of them.

    In the order of Loxone's own app: the fixed ones, then those with a
    negative id from -1 on.
    """
    modes = structure.get("operatingModes")
    if not isinstance(modes, dict):
        return []
    found = [{"id": int(mode), "name": str(name)} for mode, name in modes.items()]
    return sorted(found, key=lambda mode: (mode["id"] < 0, abs(mode["id"])))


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


def build_schedule(
    table: Any, mode_list: Any, active_mode: Any, every_mode: Iterable[dict[str, Any]] = ()
) -> dict[str, Any] | None:
    """The ``schedule`` attribute, or None before the Miniserver has sent one.

    ``from`` and ``to`` are minutes since midnight. Outside the entries of an
    operating mode, ``default`` applies. ``other_modes`` are the operating
    modes of the Miniserver that this room does not use yet.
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
    modes = parse_mode_list(mode_list)
    used = {mode["id"] for mode in modes} | {entry["mode"] for entry in entries}
    return {
        "active_mode": int(active_mode) if isinstance(active_mode, (int, float)) else None,
        "modes": modes,
        "other_modes": [mode for mode in every_mode if mode["id"] not in used],
        "default": decode_value(table.get("default_value", 0)),
        "entries": sorted(entries, key=lambda e: (e["mode"], e["from"])),
    }


def encode_value(entry: dict[str, Any]) -> int:
    """The opposite of ``decode_value``."""
    if entry["temperature_mode"] != "fixed":
        return next(n for n, name in _TEMPERATURE_MODES.items() if name == entry["temperature_mode"])
    tenths = math.floor(entry["temperature"] * 10 + 0.5) & 0xFFFF
    return (
        tenths << 8
        | _CUSTOM
        | (_HEATING if entry.get("heating") else 0)
        | (_COOLING if entry.get("cooling") else 0)
    )


def minutes(value: Any) -> int:
    """A whole number of minutes since midnight, 1440 for the end of the day."""
    return vol.All(vol.Coerce(int), vol.Range(min=0, max=MINUTES_PER_DAY))(value)


def check_times(day: dict[str, Any]) -> dict[str, Any]:
    """Entries of one operating mode: each with a length, none over another."""
    end = 0
    for entry in sorted(day["entries"], key=lambda e: e["from"]):
        if entry["from"] >= entry["to"]:
            raise vol.Invalid("An entry must end after it starts")
        if entry["from"] < end:
            raise vol.Invalid("The entries of an operating mode must not overlap")
        end = entry["to"]
    return day


def _check_temperatures(day: dict[str, Any]) -> dict[str, Any]:
    for entry in day["entries"]:
        if (entry["temperature_mode"] == "fixed") != ("temperature" in entry):
            raise vol.Invalid("A temperature belongs to the temperature mode 'fixed', and only there")
    return day


ENTRY_SCHEMA = vol.Schema(
    {
        vol.Required("from"): minutes,
        vol.Required("to"): minutes,
        vol.Required("temperature_mode"): vol.In([*_TEMPERATURE_MODES.values(), "fixed"]),
        vol.Optional("temperature"): vol.Coerce(float),
        vol.Optional("heating"): bool,
        vol.Optional("cooling"): bool,
        vol.Optional("need_activate", default=False): bool,
    }
)


def different_days(days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len({day["mode"] for day in days}) != len(days):
        raise vol.Invalid("Each operating mode can be given once")
    return days


DAYS_SCHEMA = vol.All(
    [vol.All(vol.Schema({vol.Required("mode"): vol.Coerce(int), vol.Required("entries"): [ENTRY_SCHEMA]}), check_times, _check_temperatures)],
    vol.Length(min=1),
    different_days,
)


def _special_modes(modes: list[int]) -> list[int]:
    if len(set(modes)) != len(modes):
        raise vol.Invalid("Each operating mode can be given once")
    if any(mode in WEEKDAYS for mode in modes):
        raise vol.Invalid("The weekdays always come last, leave them out")
    return modes


MODES_SCHEMA = vol.All([vol.Coerce(int)], _special_modes)


def replace_days(table: dict[str, Any], days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """All raw entries, with those of the operating modes in ``days`` replaced."""
    replaced = {day["mode"] for day in days}
    entries = [entry for entry in table["entries"] if entry["mode"] not in replaced]
    for day in days:
        entries.extend(
            {
                "mode": day["mode"],
                "from": entry["from"],
                "to": entry["to"],
                "need_activate": entry["need_activate"],
                "value": float(encode_value(entry)),
            }
            for entry in sorted(day["entries"], key=lambda e: e["from"])
        )
    # The Miniserver does not keep what applies outside the entries anyway.
    return [entry for entry in entries if entry["value"] != table["default_value"]]


def same_entries(one: list[dict[str, Any]], other: list[dict[str, Any]]) -> bool:
    """Whether two lists of raw entries say the same, in whatever order."""

    def key(entries):
        return sorted(
            (e["mode"], e["from"], e["to"], bool(e["need_activate"]), e["value"]) for e in entries
        )

    return key(one) == key(other)


def set_command(entries: list[dict[str, Any]]) -> str:
    """``set/{count}/{mode};{from};{to};{value};{needActivate}/...``

    Sent to the room controller itself, as Loxone's own app does. Its
    documentation has the last two the other way round: the Miniserver then
    reads comfort (``0;1``) as eco and clears the schedule.
    """
    return "/".join(
        [
            f"set/{len(entries)}",
            *(
                f"{e['mode']};{e['from']};{e['to']};{e['value']:.15g};{int(bool(e['need_activate']))}"
                for e in entries
            ),
        ]
    )


def modes_command(modes: Iterable[int]) -> str:
    """``modeslist/{mode},{mode},...``: the operating modes a room uses, by priority."""
    return f"modeslist/{','.join(str(mode) for mode in modes)}"
