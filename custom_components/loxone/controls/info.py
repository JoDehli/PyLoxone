"""Read-only controls that show information: Webpage.

Webpage (spec V17, "Webpage"): the low and high resolution URLs are fixed
details. The entity state is the URL, the HD URL is an attribute.

The upstream module also had the Tracker; dev has its own in tracker.py.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import Platform

from .base import ControlDef, ControlEntity, SetupContext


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


def _webpage(control: dict, ctx: SetupContext) -> list[LoxoneWebPageSensor]:
    return [LoxoneWebPageSensor(control)]


CONTROLS = (
    ControlDef(types=("Webpage",), platform=Platform.SENSOR, factory=_webpage),
)
