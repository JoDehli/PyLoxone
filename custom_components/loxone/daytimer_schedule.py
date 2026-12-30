# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""The schedule of a Daytimer (Schedule block).

It arrives like the one of a room controller (``irc_schedule.py``), but an
entry has a plain value (analog) or only says "on" (digital). The commands
were recorded in the Loxone web interface on 17.3; it always sends all entries.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

import voluptuous as vol

from .irc_schedule import MINUTES_PER_DAY, check_times, different_days, minutes, parse_mode_list

MAX_VALUE = 100000

_ENTRY_SCHEMA = vol.Schema(
    {
        vol.Required("from"): minutes,
        vol.Required("to"): minutes,
        # The range keeps out NaN and infinity.
        vol.Optional("value"): vol.All(vol.Coerce(float), vol.Range(min=-MAX_VALUE, max=MAX_VALUE)),
        vol.Optional("need_activate", default=False): bool,
    }
)
DAYS_SCHEMA = vol.All(
    [
        vol.All(
            vol.Schema({vol.Required("mode"): vol.Coerce(int), vol.Required("entries"): [_ENTRY_SCHEMA]}),
            check_times,
        )
    ],
    vol.Length(min=1),
    different_days,
)


def build_schedule(
    table: Any, mode_list: Any, active_mode: Any, every_mode: Iterable[dict[str, Any]], *, analog: bool
) -> dict[str, Any] | None:
    """The ``schedule`` attribute, or None before the Miniserver has sent one.

    Same shape as that of a room controller. A digital Daytimer is on during
    its entries and off otherwise, so it has no values: the Miniserver reports
    0 for them.
    """
    if not isinstance(table, dict) or not isinstance(table.get("entries"), list):
        return None
    entries = [
        {
            "mode": entry["mode"],
            "from": max(entry["from"], 0),
            "to": min(entry["to"], MINUTES_PER_DAY),
            **({"value": entry["value"]} if analog else {}),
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
        "default": {"value": table.get("default_value", 0.0)} if analog else {},
        "entries": sorted(entries, key=lambda e: (e["mode"], e["from"])),
    }


def replace_days(table: dict[str, Any], days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """All raw entries, with those of the operating modes in ``days`` replaced."""
    replaced = {day["mode"] for day in days}
    entries = [entry for entry in table["entries"] if entry["mode"] not in replaced]
    for day in days:
        entries.extend(
            {"mode": day["mode"], "value": 0.0, **entry} for entry in sorted(day["entries"], key=lambda e: e["from"])
        )
    return entries


def same_entries(one: list[dict[str, Any]], other: list[dict[str, Any]], *, analog: bool) -> bool:
    """Whether two lists of raw entries say the same, in whatever order."""

    def ordered(entries):
        return sorted(entries, key=lambda e: (e["mode"], e["from"], e["to"]))

    def same(a, b):
        return (
            (a["mode"], a["from"], a["to"], bool(a["need_activate"]))
            == (b["mode"], b["from"], b["to"], bool(b["need_activate"]))
            and (not analog or math.isclose(a["value"], b["value"], rel_tol=1e-6, abs_tol=1e-6))
        )

    return len(one) == len(other) and all(map(same, ordered(one), ordered(other)))


def set_command(entries: list[dict[str, Any]], *, analog: bool) -> str:
    """``set/{count}/{mode};{from};{to};{needActivate}[;{value}]/...``

    The value comes last and only for an analog Daytimer. A room controller
    has the last two the other way round.
    """
    return "/".join(
        [
            f"set/{len(entries)}",
            *(
                f"{e['mode']};{e['from']};{e['to']};{int(bool(e['need_activate']))}"
                + (f";{e['value']:.10g}" if analog else "")
                for e in entries
            ),
        ]
    )
