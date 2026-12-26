"""Presence detector (PresenceDetector), structure file 17.3 "PresenceDetector".

The main entity is the binary sensor of ``active`` (device class
``motion``: Detected / Clear; ``presence`` would show Home / Away). The
presence inputs of other blocks (Ventilation, Sauna) are made there and
stay ``presence``.

States used: ``active`` (presence), ``activeSince`` (seconds since 2009:
the sensor "Active since"), ``activeUntil`` / ``lockedUntil`` (seconds
since 2009, 0 = none: the sensors "Active until" / "Locked until"; not in
the structure file 17.3, but in both real structure files and the
community API documentation), ``locked`` (binary sensor "Locked"),
``infoText`` (sensor "Lock reason": why it is locked), ``time`` (the
overrun time in seconds: a number, ``time/{value}``; a sensor when the
logic sets it, ``parameterConnections`` bit 0). Details: ``maxEntries``
(most entries of its tracker, attribute ``max_entries`` of the main
sensor). The tracker (``trackerSubcontrol``) is a Tracker sub-control,
see ``tracker.py``.

``presence/{s}`` and ``deactivate/{s}`` (presence on, or off, for a
duration): the buttons "Presence on" and "Presence off", for the duration of
the number "Presence duration" (kept in Home Assistant, default 300 s).

Not used: ``{value}`` (the analog virtual input: the spec gives no limits).
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.components.number import NumberDeviceClass, NumberMode, RestoreNumber
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, Platform, UnitOfTime

from .base import ControlEntity, SetupContext
from .spec import BinarySpec, NumberSpec, SensorSpec, integer, loxone_time, spec_controls, text

# parameterConnections bit 0: the overrun time is set by the logic.
TIME_BY_LOGIC = 0x01
MAX_OVERRUN = 24 * 3600


def _time_by_logic(control: dict) -> bool:
    return bool((integer((control.get("details") or {}).get("parameterConnections")) or 0) & TIME_BY_LOGIC)


DEFAULT_PRESENCE_DURATION = 300.0


# The duration per detector (uuidAction), shared by its number and its two
# buttons; the platforms are set up separately.
PRESENCE_DURATIONS: dict[str, float] = {}


class PresenceDuration(ControlEntity, RestoreNumber):
    """How long "Presence on" / "Presence off" last (Home Assistant only)."""

    _attr_device_class = NumberDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_native_min_value = 1
    _attr_native_max_value = MAX_OVERRUN
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="presence-duration", suffix="Presence duration", icon="mdi:timer-cog-outline")
        self._attr_native_value = PRESENCE_DURATIONS.setdefault(control["uuidAction"], DEFAULT_PRESENCE_DURATION)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_number_data()) and last.native_value is not None:
            self._store(last.native_value)

    def _store(self, value: float) -> None:
        self._attr_native_value = value
        PRESENCE_DURATIONS[self.control["uuidAction"]] = value

    async def async_set_native_value(self, value: float) -> None:
        self._store(value)
        self.async_write_ha_state()


class PresenceButton(ControlEntity, ButtonEntity):
    """``presence/{s}`` or ``deactivate/{s}`` for the duration of "Presence duration"."""

    def __init__(self, control: dict, *, on: bool) -> None:
        super().__init__(control, key="presence-on" if on else "presence-off",
                         suffix="Presence on" if on else "Presence off",
                         icon="mdi:account-check" if on else "mdi:account-off")
        self._command = "presence" if on else "deactivate"

    async def async_press(self) -> None:
        seconds = int(PRESENCE_DURATIONS.get(self.control["uuidAction"], DEFAULT_PRESENCE_DURATION))
        self.send(f"{self._command}/{seconds}")


def _duration_number(control: dict, ctx: SetupContext) -> list:
    return [PresenceDuration(control)]


def _presence_buttons(control: dict, ctx: SetupContext) -> list:
    return [PresenceButton(control, on=True), PresenceButton(control, on=False)]


def _presence(control: dict, ctx: SetupContext) -> list:
    from ..binary_sensor import LoxoneDigitalSensor

    # Motion (Detected / Clear): the device class presence would show Home / Away.
    sensor = LoxoneDigitalSensor(
        {**control, "type": "presence", "model": control.get("type"), "device_class": "motion"})
    max_entries = (control.get("details") or {}).get("maxEntries")
    if max_entries is not None:
        sensor._attr_extra_state_attributes["max_entries"] = max_entries  # noqa: SLF001
    return [sensor]


CONTROLS = spec_controls(
    ("PresenceDetector",),
    extra={Platform.BINARY_SENSOR: _presence, Platform.NUMBER: _duration_number, Platform.BUTTON: _presence_buttons},
    sensors=(
        SensorSpec(key="active-since", state="activeSince", name="Active since",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time, icon="mdi:motion-sensor"),
        SensorSpec(key="active-until", state="activeUntil", name="Active until",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time, icon="mdi:timer-sand"),
        SensorSpec(key="locked-until", state="lockedUntil", name="Locked until",
                   device_class=SensorDeviceClass.TIMESTAMP, value=loxone_time, icon="mdi:lock-clock"),
        SensorSpec(key="info-text", state="infoText", name="Lock reason", value=text,
                   icon="mdi:information-outline"),
        SensorSpec(key="time", state="time", name="Overrun time", device_class=SensorDeviceClass.DURATION,
                   unit=UnitOfTime.SECONDS, when=_time_by_logic, category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        BinarySpec(key="locked", state="locked", name="Locked", icon="mdi:lock"),
    ),
    numbers=(
        NumberSpec(key="time", state="time", name="Overrun time", command="time/{value}", min=0,
                   max=MAX_OVERRUN, step=1, unit=UnitOfTime.SECONDS, device_class=NumberDeviceClass.DURATION,
                   mode=NumberMode.BOX, category=EntityCategory.CONFIG,
                   when=lambda control: not _time_by_logic(control)),
    ),
)
