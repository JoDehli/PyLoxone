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

Not exposed: the configuration mode (``mode``, ``learningStep``,
``hasEndposition``, ``availableModes``, undocumented) and the end position
adjustment (``setAdjustingEndPos``, ``endPosAdjustment``: expert mode, has
to be repeated every 200 ms).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import PERCENTAGE, EntityCategory

from .spec import BinarySpec, ButtonSpec, online, SensorSpec, SwitchSpec, integer, mapped, number, spec_controls, text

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


CONTROLS = spec_controls(
    ("Jalousie",),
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
    ),
)
