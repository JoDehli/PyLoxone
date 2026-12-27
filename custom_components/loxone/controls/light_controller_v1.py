"""Lighting controller V1 (LightController) and its ColorPicker (V1),
structure file 17.3 "LightController" and "ColorPicker".

LightController (also the hotel lighting controller): ``activeScene``
(current scene number, 0 = all off), ``sceneList`` (text
``1="Scene 1",2="Scene 2"``). Commands: ``on`` (scene 9, all on), ``off``
(scene 0), ``{sceneNumber}``, ``plus``, ``minus``. It is a light; its
scenes are the effects. Learning and deleting scenes are not exposed.

ColorPicker (V1) only appears as a sub-control of the LightController.
``pickerType`` ``Rgb`` or ``Lumitech``; state ``color`` (``hsv(h,s,v)`` or
``lumitech(brightness,kelvin)``). Commands: ``on``, ``off``,
``hsv(h,s,v)``, ``lumitech(brightness,kelvin)``. It is a light of its own,
on a device of its own (model ColorPicker) below the controller.
Favorites (``favorites``, ``setfav``) are not exposed.
"""

from __future__ import annotations

import re
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_EFFECT,
    ATTR_HS_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.const import Platform

from .base import ControlDef, ControlEntity, SetupContext
from .spec import integer, number

_SCENE = re.compile(r'(\d+)\s*=\s*"((?:[^"\\]|\\.)*)"')
_COLOR = re.compile(r"^\s*(hsv|lumitech)\s*\(([^()]*)\)\s*$", re.IGNORECASE)

KELVIN_MIN, KELVIN_MAX = 2700, 6500


def parse_scenes(text: Any) -> dict[int, str]:
    """``1="Scene 1",2="Scene 2"`` -> ``{1: "Scene 1", 2: "Scene 2"}``."""
    if not isinstance(text, str):
        return {}
    return {int(n): name.replace('\\"', '"') for n, name in _SCENE.findall(text)}


def parse_color(text: Any) -> tuple[str, list[float]] | None:
    """``hsv(0,100,100)`` / ``lumitech(100,4483)`` -> (kind, values)."""
    match = _COLOR.match(text) if isinstance(text, str) else None
    if not match:
        return None
    values = [number(v) for v in match.group(2).split(",")]
    if any(v is None for v in values):
        return None
    return match.group(1).lower(), values


class LightControllerV1(ControlEntity, LightEntity):
    """A lighting controller V1: on/off, scenes as effects."""

    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_icon = "mdi:lightbulb-group"

    def __init__(self, control: dict) -> None:
        super().__init__(control)
        states = control.get("states") or {}
        self._scene_uuid = states.get("activeScene")
        self._list_uuid = states.get("sceneList")
        self._scenes: dict[int, str] = {}
        self._scene: int | None = None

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
        if self._list_uuid in e.data:
            raw = e.data[self._list_uuid]
            # The state is a JSON object whose "text" holds the list, or the text itself.
            if isinstance(raw, dict):
                raw = raw.get("text")
            self._scenes = parse_scenes(raw)
            changed = True
        if self._scene_uuid in e.data:
            self._scene = integer(e.data[self._scene_uuid])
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
        return {"active_scene": self._scene, "scenes": self._scenes}


class ColorPickerV1(ControlEntity, LightEntity):
    """The ColorPicker (V1) of a LightController: HS (Rgb) or white (Lumitech)."""

    def __init__(self, control: dict) -> None:
        super().__init__(control)
        self._lumitech = str((control.get("details") or {}).get("pickerType", "")).lower() == "lumitech"
        modes = {ColorMode.HS, ColorMode.COLOR_TEMP} if self._lumitech else {ColorMode.HS}
        self._attr_supported_color_modes = modes
        self._attr_color_mode = ColorMode.HS
        self._attr_min_color_temp_kelvin = KELVIN_MIN
        self._attr_max_color_temp_kelvin = KELVIN_MAX
        self._color_uuid = (control.get("states") or {}).get("color")
        self._attr_is_on = None
        self._attr_brightness = None
        self._attr_hs_color = None
        self._attr_color_temp_kelvin = None

    async def event_handler(self, e) -> None:
        if not (self._color_uuid and self._color_uuid in e.data):
            return
        raw = e.data[self._color_uuid]
        parsed = parse_color(raw.get("text") if isinstance(raw, dict) else raw)
        if parsed is None:
            return
        kind, values = parsed
        if kind == "hsv" and len(values) == 3:
            hue, sat, val = values
            self._attr_color_mode = ColorMode.HS
            self._attr_hs_color = (hue, sat)
            self._attr_brightness = round(val * 255 / 100)
            self._attr_is_on = val > 0
        elif kind == "lumitech" and len(values) == 2:
            bright, kelvin = values
            self._attr_color_mode = ColorMode.COLOR_TEMP
            self._attr_color_temp_kelvin = int(kelvin)
            self._attr_brightness = round(bright * 255 / 100)
            self._attr_is_on = bright > 0
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        brightness = kwargs.get(ATTR_BRIGHTNESS, self._attr_brightness or 255)
        percent = round(brightness * 100 / 255)
        if ATTR_COLOR_TEMP_KELVIN in kwargs and self._lumitech:
            kelvin = min(max(int(kwargs[ATTR_COLOR_TEMP_KELVIN]), KELVIN_MIN), KELVIN_MAX)
            self.send(f"lumitech({percent},{kelvin})")
        elif ATTR_HS_COLOR in kwargs or (ATTR_BRIGHTNESS in kwargs and self._attr_color_mode == ColorMode.HS):
            hue, sat = kwargs.get(ATTR_HS_COLOR, self._attr_hs_color or (0, 0))
            self.send(f"hsv({round(hue)},{round(sat)},{percent})")
        elif ATTR_BRIGHTNESS in kwargs and self._attr_color_temp_kelvin:
            self.send(f"lumitech({percent},{self._attr_color_temp_kelvin})")
        else:
            self.send("on")

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.send("off")


def _controller(control: dict, ctx: SetupContext) -> list:
    return [LightControllerV1(control)]


def _color_picker(control: dict, ctx: SetupContext) -> list:
    return [ColorPickerV1(control)] if (control.get("states") or {}).get("color") else []


CONTROLS = (
    ControlDef(types=("LightController",), platform=Platform.LIGHT, factory=_controller),
    ControlDef(types=("ColorPicker",), platform=Platform.LIGHT, factory=_color_picker, subcontrols=True),
)
