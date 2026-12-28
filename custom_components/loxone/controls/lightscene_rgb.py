"""RGB lighting controller (LightsceneRGB), structure file 17.3 "LightsceneRGB".

Details: ``sceneList`` ("an array of scene names"). States: ``activeScene``
(0 = all off), ``color`` (``hsv(h, s, v)``). Commands: ``on``, ``off``,
``{sceneNumber}``, ``{sceneNumber}/learn``.

A light with on/off and the scenes as effects. The spec has no command to
set a colour, so the colour is read-only (attributes ``hs_color`` and
``brightness_percent``). The scene numbering of the list is not documented:
a list is numbered from 1 (0 is "all off"); a JSON object (as some
structure files send) is taken as ``{number: name}``. Learning scenes is not
exposed.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import ATTR_EFFECT, ColorMode, LightEntity, LightEntityFeature
from homeassistant.const import Platform

from .base import ControlDef, ControlEntity, SetupContext
from .light_scene_parsing import parse_hsv, scene_names
from .spec import integer


class LightsceneRGB(ControlEntity, LightEntity):
    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_icon = "mdi:palette"

    def __init__(self, control: dict) -> None:
        super().__init__(control)
        states = control.get("states") or {}
        self._scene_uuid = states.get("activeScene")
        self._color_uuid = states.get("color")
        self._scenes = scene_names((control.get("details") or {}).get("sceneList"))
        self._scene: int | None = None
        self._hsv: tuple[float, float, float] | None = None

    @property
    def is_on(self) -> bool | None:
        return None if self._scene is None else self._scene != 0

    @property
    def effect_list(self) -> list[str]:
        return list(self._scenes.values())

    @property
    def effect(self) -> str | None:
        return self._scenes.get(self._scene) if self._scene is not None else None

    async def event_handler(self, e) -> None:
        changed = False
        if self._scene_uuid in e.data:
            self._scene = integer(e.data[self._scene_uuid])
            changed = True
        if self._color_uuid in e.data:
            self._hsv = parse_hsv(e.data[self._color_uuid])
            changed = True
        if changed:
            self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        effect = kwargs.get(ATTR_EFFECT)
        for scene, name in self._scenes.items():
            if effect is not None and name == effect:
                self.send(str(scene))
                return
        self.send("on")

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.send("off")

    def _extra_attributes(self) -> dict[str, Any]:
        attributes: dict[str, Any] = {"active_scene": self._scene}
        if self._hsv is not None:
            attributes["hs_color"] = list(self._hsv[:2])
            attributes["brightness_percent"] = self._hsv[2]
        return attributes


def _light(control: dict, ctx: SetupContext) -> list:
    return [LightsceneRGB(control)]


CONTROLS = (ControlDef(types=("LightsceneRGB",), platform=Platform.LIGHT, factory=_light),)
