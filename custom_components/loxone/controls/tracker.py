"""Tracker (activity log), structure file 17.3 "Tracker".

State ``entries``: the entries as one string, separated by ``|``; ``\\x14``
marks a line break inside an entry. ``details.maxEntries`` is the most the
Miniserver returns.

Trackers are standalone blocks and sub-controls of other blocks (Alarm,
AlarmChain, Irrigation, MailBox, PowerUnit). As a sub-control a tracker gets
its own device (model ``Tracker``) below the parent's device.

The sensor shows the first entry (the newest, as the Loxone app shows it);
all entries are in the ``entries`` attribute. ``details.maxEntries`` is also
the diagnostic sensor "Maximum entries" on the tracker's device.

The tracker of a Wallbox2 (its charging history) has one JSON object per
entry, a session as the wallbox's ``session`` state. Those entries are
decoded: the state is the newest session (``3.25 kWh, 2023-11-14 22:13``),
the attribute ``sessions`` lists them (times as ISO text), ``total_energy``
adds up their energy.
"""

from __future__ import annotations

import json
from typing import Any

from homeassistant.const import Platform

from .base import SetupContext
from .spec import SensorSpec, integer, number, spec_controls, unix_time


def entries(value: Any) -> list[str]:
    """The entries of the ``entries`` state, line breaks as ``\\n``."""
    if not isinstance(value, str):
        return []
    return [e.replace("\x14", "\n").strip() for e in value.split("|") if e.strip()]


def session(entry: str) -> dict | None:
    """A charging session of a Wallbox2 tracker: the entry is a JSON object
    (structure file 17.3, Wallbox2 sub-control "Tracker"; fields as the
    ``session`` state). Times become ISO text, the "no price" -1337 None."""
    start = entry.find("{")
    if start < 0:
        return None
    try:
        decoded = json.loads(entry[start:])
    except ValueError:
        return None
    if not isinstance(decoded, dict):
        return None
    result = dict(decoded)
    for key in ("connect", "disconnect", "start"):
        moment = unix_time(result.get(key))
        if key in result:
            result[key] = moment.isoformat() if moment else None
    if number(result.get("price")) == -1337:
        result["price"] = None
    return result


def session_text(found: dict) -> str:
    """``3.25 kWh, 2023-11-14 22:13`` (energy and the connect time, UTC)."""
    energy = number(found.get("energy"))
    parts = [f"{energy:g} kWh" if energy is not None else "? kWh"]
    if found.get("connect"):
        parts.append(found["connect"][:16].replace("T", " "))
    return ", ".join(parts)


def _latest(value: Any) -> str | None:
    found = entries(value)
    if not found:
        return None
    charged = session(found[0])
    if charged is not None:
        return session_text(charged)
    return found[0].replace("\n", " ")[:255]


def _attributes(value: Any, control: dict) -> dict:
    found = entries(value)
    attributes = {"entries": found, "max_entries": (control.get("details") or {}).get("maxEntries")}
    sessions = [s for s in (session(e) for e in found) if s is not None]
    if sessions:
        attributes["sessions"] = sessions
        attributes["total_energy"] = round(sum(number(s.get("energy")) or 0 for s in sessions), 3)
    return attributes


def _max_entries(control: dict, ctx: SetupContext) -> list:
    """``details.maxEntries`` as a diagnostic sensor (no state: it changes
    with the structure)."""
    from .alarm_media import ZoneDetailSensor

    value = integer((control.get("details") or {}).get("maxEntries"))
    if value is None:
        return []
    return [ZoneDetailSensor(control, "max-entries", "Maximum entries", value, {}, "mdi:format-list-numbered")]


CONTROLS = spec_controls(
    ("Tracker",),
    subcontrols=True,
    sensors=(
        SensorSpec(key="", state="entries", name="", value=_latest, attributes=_attributes,
                   icon="mdi:format-list-bulleted"),
    ),
    extra={Platform.SENSOR: _max_entries},
)
