"""Tracker (activity log), structure file 17.3 "Tracker".

State ``entries``: the entries as one string, separated by ``|``; ``\\x14``
marks a line break inside an entry. ``details.maxEntries`` is the most the
Miniserver returns.

Trackers are standalone blocks and sub-controls of other blocks (Alarm,
AlarmChain, Irrigation, MailBox, PowerUnit). As a sub-control a tracker gets
its own device (model ``Tracker``) below the parent's device.

The sensor shows the first entry (the newest, as the Loxone app shows it);
all entries are in the ``entries`` attribute.
"""

from __future__ import annotations

from typing import Any

from .spec import SensorSpec, spec_controls


def entries(value: Any) -> list[str]:
    """The entries of the ``entries`` state, line breaks as ``\\n``."""
    if not isinstance(value, str):
        return []
    return [e.replace("\x14", "\n").strip() for e in value.split("|") if e.strip()]


def _latest(value: Any) -> str | None:
    found = entries(value)
    return found[0].replace("\n", " ")[:255] if found else None


def _attributes(value: Any, control: dict) -> dict:
    return {"entries": entries(value), "max_entries": (control.get("details") or {}).get("maxEntries")}


CONTROLS = spec_controls(
    ("Tracker",),
    subcontrols=True,
    sensors=(
        SensorSpec(key="", state="entries", name="", value=_latest, attributes=_attributes,
                   icon="mdi:format-list-bulleted"),
    ),
)
