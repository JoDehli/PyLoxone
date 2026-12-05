"""Read-only controls that show information: Webpage and Tracker.

Webpage (spec V17, "Webpage"): the low and high resolution URLs are fixed
details. The entity state is the URL, the HD URL is an attribute.

Tracker (spec V17, "Tracker"): one state ``entries`` with the last events,
separated by ``|``. ``\\x14`` marks a line break inside an entry. The state is
the number of entries, the entries themselves are an attribute.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import Platform

from .base import ControlDef, ControlEntity, SetupContext

_ENTRY_SEPARATOR = "|"
_LINE_BREAK = "\x14"


def parse_tracker_entries(text: str) -> list[str]:
    """Split the ``entries`` state into events; empty parts are dropped."""
    entries = []
    for part in text.split(_ENTRY_SEPARATOR):
        entry = part.replace(_LINE_BREAK, "\n").strip()
        if entry:
            entries.append(entry)
    return entries


class LoxoneWebPageSensor(ControlEntity, SensorEntity):
    """The low resolution URL of a Webpage control; the HD URL is an attribute."""

    _attr_icon = "mdi:web"

    def __init__(self, control: dict) -> None:
        super().__init__(control)
        details = self.details
        self._attr_native_value = details.get("url")
        self._url_hd = details.get("urlHd")

    def _extra_attributes(self) -> dict[str, Any]:
        return {"url_hd": self._url_hd}


class LoxoneTrackerSensor(ControlEntity, SensorEntity):
    """Number of recent tracker events; the events are in the ``entries`` attribute."""

    _attr_icon = "mdi:format-list-bulleted-type"

    def __init__(self, control: dict) -> None:
        super().__init__(control)
        self.states = control.get("states") or {}
        self._entries: list[str] = []
        self._attr_native_value = 0

    async def event_handler(self, e) -> None:
        uuid = self.states.get("entries")
        if uuid in e.data:
            self._entries = parse_tracker_entries(str(e.data[uuid]))
            self._attr_native_value = len(self._entries)
            self.async_write_ha_state()

    def _extra_attributes(self) -> dict[str, Any]:
        return {
            "entries": self._entries,
            "max_entries": self.details.get("maxEntries"),
        }


def _webpage(control: dict, ctx: SetupContext) -> list[LoxoneWebPageSensor]:
    return [LoxoneWebPageSensor(control)]


def _tracker(control: dict, ctx: SetupContext) -> list[LoxoneTrackerSensor]:
    return [LoxoneTrackerSensor(control)]


CONTROLS = (
    ControlDef(types=("Webpage",), platform=Platform.SENSOR, factory=_webpage),
    ControlDef(types=("Tracker",), platform=Platform.SENSOR, factory=_tracker),
)
