"""Blinds, shutters, curtains and roof shading (Jalousie), structure file 17.3.

The cover itself is ``LoxoneJalousie`` in ``cover.py`` (``covers.py``).
This module adds the other states and commands of the spec, chosen by the
configuration:

* ``details.animation`` (0 blinds, 1 shutters, 2 curtain both sides,
  3 not supported, 4 curtain left, 5 curtain right) names the direction of
  the buttons: "Full up" / "Full down" for blinds and shutters, "Fully
  open" / "Fully close" for a curtain on both sides, "Full left" / "Full
  right" for a curtain on one side (it opens towards its side). Slats
  (``shadePosition``, the button "Shade", the slat target) only exist for
  blinds (animation 0).
* ``details.isAutomatic`` (automatic blinds): the switch "Automatic"
  (``autoActive``, ``auto`` / ``NoAuto``) and "Automatic allowed".
* ``details.type`` 502 is a roof window shading (cover device class
  ``shade``).

States used: ``locked`` (output QI: not even the safety position is
allowed), ``safetyActive`` (safety shutdown), ``autoAllowed``,
``autoActive``, ``infoText`` (what caused the lock or the safety),
``deviceState`` (0 no device, 1 offline, 2 online), ``targetPosition``,
``targetPositionLamelle`` (Home Assistant style: 100 = open, horizontal).
Commands used: ``FullUp``, ``FullDown``, ``stop``, ``shade``, ``auto``,
``NoAuto``.

The configuration mode (``mode``, ``learningStep``, ``hasEndposition``,
"ConfigMode, not documented") is shown as raw diagnostic sensors, disabled
by default.

End position adjustment (expert mode permission needed; entities disabled
by default): the switch "End position adjustment" sends
``setAdjustingEndPos/1`` and repeats it every 4 s (the Miniserver ends the
mode 15 s after the last command), for at most 5 minutes; off sends
``endPosAdjustment/0`` and ``setAdjustingEndPos/0``. While it is on, the
switches "Adjust up" and "Adjust down" drive the outputs:
``endPosAdjustment/{bits}`` repeated every 200 ms (the outputs stop 600 ms
after the last one), for at most 10 s. Bits from the spec's list: 0x01 down
output, 0x02 up output (its examples say the reverse). The sensor "End
position outputs" shows ``adjustingEndPos``. The position and the slats in
one command (``manualPosBlind``) is the action ``loxone.set_position_and_tilt``
(cover.py).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import PERCENTAGE, EntityCategory

import asyncio
import logging

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import Platform
from homeassistant.exceptions import HomeAssistantError

from .base import ControlEntity, SetupContext
from .spec import BinarySpec, ButtonSpec, online, SensorSpec, SwitchSpec, integer, mapped, number, spec_controls, text

_LOGGER = logging.getLogger(__name__)
KEEPALIVE = 4.0
MODE_LIMIT = 300.0
REPEAT = 0.2
OUTPUT_LIMIT = 10.0
DOWN_BIT, UP_BIT = 0x01, 0x02

BLINDS, SHUTTERS, CURTAIN_BOTH, NOT_SUPPORTED, CURTAIN_LEFT, CURTAIN_RIGHT = 0, 1, 2, 3, 4, 5
ROOF_SHADE_TYPE = 502
DEVICE_STATE = {0: "no_device", 1: "offline", 2: "online"}

# Per animation: the names of the "open" and "close" direction.
DIRECTIONS: dict[int, tuple[str, str]] = {
    CURTAIN_BOTH: ("Fully open", "Fully close"),
    CURTAIN_LEFT: ("Full left", "Full right"),
    CURTAIN_RIGHT: ("Full right", "Full left"),
}
DEFAULT_DIRECTIONS = ("Full up", "Full down")
OPEN_DIRECTION = {CURTAIN_BOTH: "both_sides", CURTAIN_LEFT: "left", CURTAIN_RIGHT: "right"}


def animation(control: dict) -> int | None:
    """The animation of a Jalousie, or None when it has none."""
    value = (control.get("details") or {}).get("animation")
    # Older structure files have a bool here: True reads as 1 (shutters), as before.
    return int(value) if isinstance(value, bool) else integer(value)


def open_direction(control: dict) -> str:
    """Where the cover moves when it opens: up, left, right or both_sides."""
    return OPEN_DIRECTION.get(animation(control), "up")


def has_slats(control: dict) -> bool:
    return animation(control) in (BLINDS, None) and bool((control.get("states") or {}).get("shadePosition"))


def is_automatic(control: dict) -> bool:
    return bool((control.get("details") or {}).get("isAutomatic"))


def _animation_is(*values: int | None):
    return lambda control: (animation(control) if animation(control) in DIRECTIONS else None) in values


def _ha_percent(value: Any) -> float | None:
    """A Loxone 0..1 (0 = up / horizontal) as Home Assistant's 0..100 (100 = open)."""
    fraction = number(value)
    return None if fraction is None else round((1 - fraction) * 100, 1)


def _direction_buttons() -> tuple[ButtonSpec, ...]:
    buttons = []
    for animations, (opened, closed) in (((None,), DEFAULT_DIRECTIONS),
                                         *(((a,), names) for a, names in DIRECTIONS.items())):
        when = _animation_is(*animations)
        buttons += [
            ButtonSpec(key="full-up", command="FullUp", name=opened, when=when, icon="mdi:arrow-collapse-up"
                       if animations == (None,) else "mdi:arrow-expand-horizontal"),
            ButtonSpec(key="full-down", command="FullDown", name=closed, when=when, icon="mdi:arrow-collapse-down"
                       if animations == (None,) else "mdi:arrow-collapse-horizontal"),
        ]
    return tuple(buttons)


def end_position_outputs(value: Any) -> str | None:
    bits = integer(value)
    if bits is None:
        return None
    return {0: "off", DOWN_BIT: "down", UP_BIT: "up", DOWN_BIT | UP_BIT: "both"}.get(bits & 3, "off")


class EndPositionAdjuster:
    """The adjustment mode of one Jalousie and the outputs its switches want on."""

    def __init__(self, send) -> None:
        self.send = send
        self.active = False
        self.bits = 0
        self.entities: list = []
        self._mode_task: asyncio.Task | None = None
        self._output_task: asyncio.Task | None = None

    def _write(self) -> None:
        for entity in self.entities:
            if entity.hass is not None and entity.entity_id:
                entity.async_write_ha_state()

    async def start(self, hass) -> None:
        self.active = True
        self.send("setAdjustingEndPos/1")
        self._mode_task = hass.async_create_background_task(self._keep_alive(), "loxone end position adjustment")
        self._write()

    async def _keep_alive(self) -> None:
        loop = asyncio.get_running_loop()
        end = loop.time() + MODE_LIMIT
        try:
            while loop.time() < end:
                await asyncio.sleep(KEEPALIVE)
                self.send("setAdjustingEndPos/1")
        except asyncio.CancelledError:
            return
        _LOGGER.info("End position adjustment ended after %s s", MODE_LIMIT)
        await self.stop(cancel_mode=False)

    async def stop(self, cancel_mode: bool = True) -> None:
        self.bits = 0
        for task in (self._output_task, self._mode_task if cancel_mode else None):
            if task is not None and not task.done():
                task.cancel()
        self._output_task = None
        self._mode_task = None
        if self.active:
            self.send("endPosAdjustment/0")
            self.send("setAdjustingEndPos/0")
        self.active = False
        self._write()

    async def output(self, hass, bit: int, on: bool) -> None:
        if on and not self.active:
            raise HomeAssistantError("Switch on the end position adjustment first")
        self.bits = (self.bits | bit) if on else (self.bits & ~bit)
        self.send(f"endPosAdjustment/{self.bits}")
        if self.bits and (self._output_task is None or self._output_task.done()):
            self._output_task = hass.async_create_background_task(self._repeat(), "loxone end position output")
        self._write()

    async def _repeat(self) -> None:
        loop = asyncio.get_running_loop()
        end = loop.time() + OUTPUT_LIMIT
        try:
            while self.bits and self.active and loop.time() < end:
                await asyncio.sleep(REPEAT)
                if self.bits:
                    self.send(f"endPosAdjustment/{self.bits}")
        except asyncio.CancelledError:
            return
        if self.bits:
            self.bits = 0
            self.send("endPosAdjustment/0")
            self._write()


class _AdjustSwitch(ControlEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, control: dict, adjuster: EndPositionAdjuster, key: str, name: str, icon: str) -> None:
        super().__init__(control, key=key, suffix=name, icon=icon)
        self._adjuster = adjuster
        adjuster.entities.append(self)

    async def async_will_remove_from_hass(self) -> None:
        await self._adjuster.stop()
        await super().async_will_remove_from_hass()


class EndPositionAdjustmentSwitch(_AdjustSwitch):
    @property
    def is_on(self) -> bool:
        return self._adjuster.active

    async def async_turn_on(self, **kwargs: Any) -> None:
        if not self._adjuster.active:
            await self._adjuster.start(self.hass)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._adjuster.stop()


class EndPositionOutputSwitch(_AdjustSwitch):
    def __init__(self, control: dict, adjuster: EndPositionAdjuster, bit: int, key: str, name: str,
                 icon: str) -> None:
        super().__init__(control, adjuster, key, name, icon)
        self._bit = bit

    @property
    def available(self) -> bool:
        return self._adjuster.active and super().available

    @property
    def is_on(self) -> bool:
        return bool(self._adjuster.bits & self._bit)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._adjuster.output(self.hass, self._bit, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._adjuster.output(self.hass, self._bit, False)


def _end_position_switches(control: dict, ctx: SetupContext) -> list:
    if not (control.get("states") or {}).get("adjustingEndPos"):
        return []
    adjuster = EndPositionAdjuster(lambda command: None)
    entities = [
        EndPositionAdjustmentSwitch(control, adjuster, "end-position-adjustment", "End position adjustment",
                                    "mdi:arrow-expand-vertical"),
        EndPositionOutputSwitch(control, adjuster, UP_BIT, "end-position-up", "Adjust up", "mdi:arrow-up-bold"),
        EndPositionOutputSwitch(control, adjuster, DOWN_BIT, "end-position-down", "Adjust down",
                                "mdi:arrow-down-bold"),
    ]
    # The commands go out through the mode switch (all three are the same control).
    adjuster.send = lambda command: entities[0].send(command)
    return entities


_CONFIG_MODE = {"category": EntityCategory.DIAGNOSTIC, "enabled": False}

CONTROLS = spec_controls(
    ("Jalousie",),
    extra={Platform.SWITCH: _end_position_switches},
    buttons=(
        *_direction_buttons(),
        ButtonSpec(key="stop", command="stop", name="Stop", icon="mdi:stop"),
        ButtonSpec(key="shade", command="shade", name="Shade", when=has_slats, icon="mdi:blinds"),
    ),
    switches=(
        SwitchSpec(key="automatic", state="autoActive", name="Automatic", on="auto", off="NoAuto",
                   when=is_automatic, icon="mdi:weather-sunny"),
    ),
    binary_sensors=(
        # deviceState: 0 no device, 1 offline, 2 online.
        online("deviceState", (2,), unknown=(0,)),
        BinarySpec(key="locked", state="locked", name="Locked", icon="mdi:lock"),
        BinarySpec(key="safety", state="safetyActive", name="Safety shutdown",
                   device_class=BinarySensorDeviceClass.SAFETY),
        BinarySpec(key="auto-allowed", state="autoAllowed", name="Automatic allowed", when=is_automatic,
                   category=EntityCategory.DIAGNOSTIC),
    ),
    sensors=(
        SensorSpec(key="info-text", state="infoText", name="Info", value=text, icon="mdi:information-outline"),
        SensorSpec(key="device-state", state="deviceState", name="Device state", device_class=SensorDeviceClass.ENUM,
                   options=tuple(DEVICE_STATE.values()), value=mapped(DEVICE_STATE),
                   category=EntityCategory.DIAGNOSTIC),
        SensorSpec(key="target-position", state="targetPosition", name="Target position", unit=PERCENTAGE,
                   value=_ha_percent, icon="mdi:target"),
        SensorSpec(key="target-slats", state="targetPositionLamelle", name="Target slat position", unit=PERCENTAGE,
                   value=_ha_percent, when=lambda control: animation(control) in (BLINDS, None),
                   icon="mdi:blinds-horizontal"),
        SensorSpec(key="end-position-outputs", state="adjustingEndPos", name="End position outputs",
                   device_class=SensorDeviceClass.ENUM, options=("off", "down", "up", "both"),
                   value=end_position_outputs, icon="mdi:arrow-expand-vertical", **_CONFIG_MODE),
        SensorSpec(key="config-mode", state="mode", name="Configuration mode", icon="mdi:cog", **_CONFIG_MODE),
        SensorSpec(key="learning-step", state="learningStep", name="Learning step", icon="mdi:school",
                   **_CONFIG_MODE),
        SensorSpec(key="has-end-position", state="hasEndposition", name="Has end position", icon="mdi:cog",
                   **_CONFIG_MODE),
    ),
)
