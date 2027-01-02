# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""The activity log of a presence detector or an alarm.

These controls have no ``hasHistory``. Their log is the state ``entries`` of
their ``Tracker`` sub-control, which the Miniserver sends without a request.
"""

from __future__ import annotations

from datetime import datetime, tzinfo
from typing import Any

from homeassistant.util import dt as dt_util

# A line break inside the text of an entry.
_LINE_BREAK = "\x14"

# Controls with their log in a ``Tracker`` sub-control.
_TRACKER_TYPES = frozenset({"Alarm", "PresenceDetector", "SmokeAlarm"})

# The Loxone app shows the last two triggers of an alarm.
_MAX_TRIGGERS = 2


def _tracker(control: dict) -> dict:
    """The sub-control with the log of a control, or nothing."""
    if control.get("type") in _TRACKER_TYPES:
        for sub in (control.get("subControls") or {}).values():
            if sub.get("type") == "Tracker":
                return sub
    return {}


def tracker_state_uuid(control: dict) -> str | None:
    """The uuid of the state with the log of a control."""
    return (_tracker(control).get("states") or {}).get("entries")


def tracker_max_entries(control: dict) -> int | None:
    """The most entries the log of a control can have."""
    if not tracker_state_uuid(control):
        return None
    return (_tracker(control).get("details") or {}).get("maxEntries")


def miniserver_time_uuid(structure_file: dict | None) -> str | None:
    """The uuid of the state with the time and UTC offset of the Miniserver."""
    return ((structure_file or {}).get("globalStates") or {}).get("miniserverTime")


def presence_log_state_uuids(structure_file: dict | None) -> frozenset[str]:
    """The uuids of the states needed to read the logs in the sub-controls."""
    uuids: set[str] = set()
    controls = list(((structure_file or {}).get("controls") or {}).values())
    while controls:
        control = controls.pop()
        if uuid := tracker_state_uuid(control):
            uuids.add(uuid)
        controls.extend((control.get("subControls") or {}).values())
    if uuids and (time_uuid := miniserver_time_uuid(structure_file)):
        uuids.add(time_uuid)
    return frozenset(uuids)


def miniserver_time_zone(raw: Any) -> tzinfo:
    """The time zone of the Miniserver, from its state ``miniserverTime``.

    The state holds the local time with its UTC offset, for example
    ``2017-07-03 13:01:36 +02:00:00``, but not the name of the time zone. If
    Home Assistant had the same offset at that time, its time zone is used, as
    it also knows when daylight saving time changes. Otherwise it is the offset.
    """
    home_assistant = dt_util.get_default_time_zone()
    try:
        date, time, offset = raw.split()
        when = datetime.fromisoformat(f"{date} {time}{offset}")
    except (AttributeError, ValueError):
        return home_assistant
    if when.tzinfo is None or when.astimezone(home_assistant).utcoffset() == when.utcoffset():
        return home_assistant
    return when.tzinfo


def parse_tracker_entries(raw: Any, time_zone: tzinfo) -> list[dict[str, Any]]:
    """Read ``date time text|date time text|…``, in the order of ``gethistory``.

    The times are local to the Miniserver, in ``time_zone``. An entry without a
    valid time is left out.
    """
    entries: list[tuple[datetime, str]] = []
    for entry in raw.split("|") if isinstance(raw, str) else ():
        date, _, rest = entry.strip(" \r\n").partition(" ")
        time, _, text = rest.partition(" ")
        try:
            when = datetime.fromisoformat(f"{date} {time}")
        except ValueError:
            continue
        entries.append((when.replace(tzinfo=time_zone), text.replace(_LINE_BREAK, "\n")))
    # By the full time: entries of one second keep their order.
    entries.sort(key=lambda item: item[0])
    return [{"ts": int(when.timestamp()), "what": text} for when, text in entries]


def parse_alarm_start(raw: Any) -> datetime | None:
    """The state ``startTime`` of an alarm, local to the Miniserver.

    The Miniserver sends a text like ``2026-01-15 07:30:10``, which is empty
    without an alarm.
    """
    try:
        return datetime.fromisoformat(raw.strip()).replace(tzinfo=None)
    except (AttributeError, ValueError):
        return None


def alarm_triggers(raw_entries: Any, started: datetime | None) -> list[str]:
    """What triggered the alarm since ``started``: the last two, oldest first.

    Both times are local to the Miniserver, so no time zone is needed.
    """
    if started is None:
        return []
    zone = dt_util.UTC
    since = int(started.replace(tzinfo=zone).timestamp())
    entries = parse_tracker_entries(raw_entries, zone)
    return [entry["what"] for entry in entries if entry["ts"] >= since][-_MAX_TRIGGERS:]
