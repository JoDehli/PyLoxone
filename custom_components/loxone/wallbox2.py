# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""
Loxone Wallbox2 (Wallbox Gen. 2)

Entities for the ``Wallbox2`` control of the structure file (Loxone structure
file V17.0, section "Wallbox2"):

* switch        - charging allowed / enabled       (``allow/on`` / ``allow/off``);
                  its attributes are the values, prices and limits of the
                  wallbox and its charging session, and its actions set
                  the mode, the limit and the mode after unplugging
                  (``modeUnplug/<id>``), so it is enough for a card
* select        - charging mode 1-5 and manual     (``setmode/<id>``)
* number        - manual charging limit in kW      (``manualLimit/<kW>``)
* binary_sensor - vehicle connected, charging active, load shedding,
                  phase switching

All entities of one Wallbox2 control share a device. Commands are sent through
the regular ``SENDDOMAIN`` event, like every other platform of this component.

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime
from typing import Any

from homeassistant.components.binary_sensor import (BinarySensorDeviceClass,
                                                    BinarySensorEntity)
from homeassistant.components.number import (NumberDeviceClass, NumberEntity,
                                             NumberMode)
from homeassistant.components.select import SelectEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfPower
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .const import SENDDOMAIN
from .controls.base import ControlEntity
from .helpers import clean_unit

_LOGGER = logging.getLogger(__name__)

WALLBOX2_TYPE = "Wallbox2"

# Commands of the Wallbox2 control (structure file V17.0, p. 147)
CMD_ALLOW_ON = "allow/on"
CMD_ALLOW_OFF = "allow/off"
CMD_SET_MODE = "setmode/{}"
CMD_MANUAL_LIMIT = "manualLimit/{}"
CMD_UNPLUG_MODE = "modeUnplug/{}"

# Mode id of the manual mode (cannot be renamed, the limit can be changed)
MANUAL_MODE_ID = 99
# ``modeUnplug``: the mode does not change when the vehicle is unplugged
KEEP_MODE_ID = 0

# Sent instead of a price when there is none (since 15.1)
NO_PRICE = -1337

# ``loadshed``. The structure file only calls it a flag, the values are those of
# the Loxone app, which takes every other value for a pause.
LOAD_SHEDDING = {0: "none", 1: "paused", 2: "reduced"}

# ``temporaryLimitation``. 4 is not in the structure file, the Loxone app has it.
TEMPORARY_LIMITATIONS = {0: "none", 1: "blocked", 2: "reduced", 3: "increased", 4: "start_delayed"}

# Bits of ``limitedBy``, see WallboxManager in the structure file
LIMITATION_CAUSES = {
    1: "eco",
    2: "line_protection",
    4: "parent_line_protection",
    8: "max_total_power",
}

# Bits of the detail ``connectedInputs``
INPUT_ALLOW_CHARGING = 1
INPUT_VEHICLE_CONNECTED = 2
INPUT_POWER = 4
INPUT_METER_READING = 8


def _truthy(value) -> bool | None:
    """Loxone sends booleans as 0/1 numbers (sometimes as strings).

    Returns None for a value that cannot be read, so a broken state shows up as
    "unknown" instead of pretending to be "off".
    """
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number > 0


def build_mode_options(details: dict) -> tuple[list[str], dict[int, str], dict[str, int]]:
    """Build the select options from the ``modes`` detail."""
    return build_mode_options_from_list(details.get("modes") or [])


def parse_modes(value) -> list | None:
    """Parse the ``modes`` state (a JSON array, as text or already decoded).

    The Loxone app also reads objects without the brackets around them.
    """
    if isinstance(value, dict):
        return [value]
    if isinstance(value, str):
        value = value.strip()
        if value and not value.startswith("["):
            value = f"[{value}]"
        try:
            value = json.loads(value)
        except ValueError:
            return None
    return value if isinstance(value, list) else None


def merge_modes(configured: list, pushed: list) -> list:
    """The configured modes with the values of the ``modes`` state.

    As in the Loxone app, a pushed mode only replaces the fields it has. A mode
    that is not in the structure file is added.
    """
    merged: dict[Any, dict] = {}
    for mode in (*configured, *pushed):
        if isinstance(mode, dict) and isinstance(mode.get("id"), (int, float, str)):
            merged[mode["id"]] = {**merged.get(mode["id"], {}), **mode}
    return list(merged.values())


def _number(value) -> float | None:
    """A finite number, or None."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _limit(value) -> float | None:
    """The Miniserver sends 4.159999999999999 for 4.16."""
    number = _number(value)
    return None if number is None else round(number, 2)


def _whole_number(value) -> int | None:
    number = _number(value)
    return int(number) if number is not None and number.is_integer() else None


def _price(value) -> float | None:
    number = _number(value)
    return None if number is None or round(number) == NO_PRICE else number


def _time(value) -> str | None:
    """A unix timestamp as local time; 0 stands for "not yet"."""
    number = _number(value)
    if number is None or number <= 0:
        return None
    try:
        return dt_util.as_local(datetime.fromtimestamp(number, dt_util.UTC)).isoformat()
    except (OverflowError, OSError, ValueError):
        return None


def _text(value) -> str | None:
    return None if value is None or value == "" else str(value)


def _load_shedding(value) -> str | None:
    number = _whole_number(value)
    return None if number is None else LOAD_SHEDDING.get(number, "paused")


def _limitation_causes(value) -> list[str] | None:
    number = _whole_number(value)
    return None if number is None else [name for bit, name in LIMITATION_CAUSES.items() if number & bit]


def power_range(details: dict) -> tuple[float, float]:
    """The charging power the wallbox allows; ``ValueError`` without a valid one."""
    try:
        low, high = float(details["min"]), float(details["max"])
    except (KeyError, TypeError) as error:
        raise ValueError("no wallbox power range") from error
    if not (math.isfinite(low) and math.isfinite(high)) or not 0 <= low <= high:
        raise ValueError(f"invalid wallbox power range {low}..{high}")
    return low, high


def parse_session(value) -> dict:
    """Parse the ``session`` state (a JSON object); it is empty without one."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def build_mode_options_from_list(
    modes: list,
) -> tuple[list[str], dict[int, str], dict[str, int]]:
    """Build the select options from a list of mode objects.

    Returns the ordered option labels plus both lookup maps. A mode without a
    configured name is called "Mode <id>", the manual mode "Manual". The manual
    mode is always offered, even when the structure file omits it.
    """
    entries: list[tuple[int, str]] = []
    seen: set[int] = set()
    for mode in modes:
        try:
            mode_id = int(mode.get("id"))
        except (TypeError, ValueError, AttributeError):
            continue
        if mode_id in seen:
            continue
        seen.add(mode_id)
        name = (mode.get("name") or "").strip()
        if not name:
            name = "Manual" if mode_id == MANUAL_MODE_ID else f"Mode {mode_id}"
        entries.append((mode_id, name))
    if MANUAL_MODE_ID not in seen:
        entries.append((MANUAL_MODE_ID, "Manual"))

    options: list[str] = []
    id_to_label: dict[int, str] = {}
    label_to_id: dict[str, int] = {}
    for mode_id, label in entries:
        candidate = label
        index = 2
        while candidate in label_to_id:  # select options must be unique
            candidate = f"{label} ({index})"
            index += 1
        options.append(candidate)
        id_to_label[mode_id] = candidate
        label_to_id[candidate] = mode_id
    return options, id_to_label, label_to_id


class LoxoneWallbox2Entity(ControlEntity):
    """Common base: one entity per aspect of a Wallbox2 control."""

    # Key into the control's ``states`` dict this entity follows
    _state_key: str = ""
    # Suffix that keeps the unique id different from the control's uuidAction
    _suffix: str = ""
    # Name part appended to the control name
    _label: str = ""
    _attr_translation_key = "wallbox"

    def __init__(self, control: dict):
        control = {**control, "name": control.get("name", "Wallbox")}
        # uuidAction is shared by all aspects, so the suffix is the key.
        super().__init__(control, key=self._suffix)
        self.states = control.get("states") or {}
        self._attr_name = f"{control['name']} {self._label}".strip()

    def _send(self, command: str) -> None:
        """Send a command to the Wallbox2 control."""
        self.hass.bus.async_fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value=command)
        )

    def _handle_value(self, value) -> None:
        """Store a pushed value. Implemented by the subclasses."""
        raise NotImplementedError

    async def event_handler(self, e):
        """Follow the state uuid of this aspect."""
        state_uuid = self.states.get(self._state_key)
        if state_uuid and state_uuid in e.data:
            self._handle_value(e.data[state_uuid])
            self.async_write_ha_state()

    @property
    def extra_state_attributes(self):
        return {
            **self._attr_extra_state_attributes,
            "state_key": self._state_key,
            "state_uuid": self.states.get(self._state_key),
            "device_type": self.type,
            "platform": "loxone",
        }


class LoxoneWallbox2Switch(LoxoneWallbox2Entity, SwitchEntity):
    """Charging allowed (``enabled`` state, ``allow/on`` / ``allow/off``).

    The main entity of the wallbox: what has no entity of its own is an
    attribute here. An attribute is left out when the control does not have the
    state or nothing is connected to its input, and is ``None`` until the first
    value arrives or when the value is not known.
    """

    _state_key = "enabled"
    _suffix = "allow"
    _label = "Charging allowed"

    # They change all the time while a vehicle is charging.
    _unrecorded_attributes = frozenset(
        {"charging_power", "meter_reading", "session_power", "session_energy", "session_price"}
    )

    # state key -> attribute, reader of the value
    _VALUES = {
        "connected": ("vehicle_connected", _truthy),
        "active": ("charging", _truthy),
        "phaseSwitching": ("phase_switching", _truthy),
        "limit": ("limit", _limit),
        "actual": ("charging_power", _number),
        "total": ("meter_reading", _number),
        "pricePerkWh": ("price_per_kwh", _price),
        "pricePerHour": ("price_per_hour", _price),
        "priority": ("priority", _truthy),
        "limitedBy": ("limited_by", _limitation_causes),
        "loadshed": ("load_shedding", _load_shedding),
        "temporaryLimitation": ("temporary_limitation", lambda v: TEMPORARY_LIMITATIONS.get(_whole_number(v))),
    }
    # field of ``session`` -> attribute, reader of the value
    _SESSION = {
        "connect": ("session_connected_at", _time),
        "disconnect": ("session_disconnected_at", _time),
        "start": ("session_started_at", _time),
        "energy": ("session_energy", _number),
        "power": ("session_power", _number),
        "price": ("session_price", _price),
        "user": ("session_user", _text),
    }
    # The same, for fields that only some wallboxes send
    _SESSION_OPTIONAL = {
        "extAuthority": ("session_approved_by", _text),
        "requestedEnergy": ("session_requested_energy", _number),
        "vehicle": ("session_vehicle", _text),
    }
    # attribute -> input it needs
    _INPUTS = {
        "vehicle_connected": INPUT_VEHICLE_CONNECTED,
        "charging_power": INPUT_POWER,
        "session_power": INPUT_POWER,
        "meter_reading": INPUT_METER_READING,
        "session_energy": INPUT_METER_READING,
        "session_connected_at": INPUT_VEHICLE_CONNECTED,
        "session_disconnected_at": INPUT_VEHICLE_CONNECTED,
    }

    def __init__(self, control: dict, currency: str | None = None):
        super().__init__(control)
        self._attr_is_on = None
        self._currency = currency
        # Raw values by state key
        self._values: dict[str, Any] = {}
        self._connected_inputs = _whole_number(self.details.get("connectedInputs"))
        self._modes = merge_modes(self.details.get("modes") or [], [])

    async def event_handler(self, e):
        """Follow all states that are shown here."""
        received = {
            key: e.data[uuid]
            for key in (*self._VALUES, "session", "mode", "modes", "modeUnplug", "stateOfCharge")
            if (uuid := self.states.get(key)) and uuid in e.data
        }
        self._values.update(received)
        if (pushed := parse_modes(received.get("modes"))) is not None:
            self._modes = merge_modes(self._modes, pushed)
        enabled_uuid = self.states.get(self._state_key)
        if enabled_uuid and enabled_uuid in e.data:
            self._handle_value(e.data[enabled_uuid])
        elif not received:
            return
        self.async_write_ha_state()

    def _has_input(self, flag: int) -> bool:
        """Whether something is connected; older Miniservers do not tell."""
        return self._connected_inputs is None or bool(self._connected_inputs & flag)

    def _unplug_modes(self) -> dict[int, str]:
        """The modes the Loxone app offers for an unplugged vehicle."""
        return {
            mode_id: name
            for mode in self._modes
            if (mode_id := _whole_number(mode.get("id"))) not in (None, KEEP_MODE_ID, MANUAL_MODE_ID)
            and (name := str(mode.get("name") or "").strip())
        }

    @property
    def extra_state_attributes(self):
        attributes = {
            name: read(self._values.get(key))
            for key, (name, read) in self._VALUES.items()
            if key in self.states
        }
        if "mode" in self.states:
            _, names, _ = build_mode_options_from_list(self._modes)
            mode_id = _whole_number(self._values.get("mode"))
            attributes["mode_id"] = mode_id
            attributes["mode"] = names.get(mode_id)
            attributes["modes"] = {str(key): name for key, name in names.items()}
        if "limit" in self.states:
            try:
                attributes["min_limit"], attributes["max_limit"] = power_range(self.details)
            except ValueError:
                pass
        if "session" in self.states:
            session = parse_session(self._values.get("session"))
            attributes |= {name: read(session.get(key)) for key, (name, read) in self._SESSION.items()}
            for key, (name, read) in self._SESSION_OPTIONAL.items():
                value = read(session.get(key))
                # A negative number stands for "not known" in the Loxone app.
                if value is not None and (_number(value) is None or _number(value) >= 0):
                    attributes[name] = value
        charge = _number(self._values.get("stateOfCharge"))
        if charge is not None and charge > 0:
            attributes["state_of_charge"] = charge
        if "modeUnplug" in self.states:
            mode_id = _whole_number(self._values.get("modeUnplug"))
            attributes["unplug_mode_id"] = mode_id
            modes = self._unplug_modes()
            attributes["unplug_mode"] = modes.get(mode_id)
            attributes["unplug_modes"] = {str(key): name for key, name in modes.items()}

        attributes = {
            name: value
            for name, value in attributes.items()
            if name not in self._INPUTS or self._has_input(self._INPUTS[name])
        }
        if attributes.keys() & {"charging_power", "session_power"}:
            attributes["power_unit"] = clean_unit(self.details.get("actualFormat") or "") or UnitOfPower.KILO_WATT
        if attributes.keys() & {"meter_reading", "session_energy"}:
            attributes["energy_unit"] = clean_unit(self.details.get("totalFormat") or "") or UnitOfEnergy.KILO_WATT_HOUR
        if self._currency and attributes.keys() & {"price_per_kwh", "price_per_hour", "session_price"}:
            attributes["currency"] = self._currency
        if self._connected_inputs is not None:
            attributes["allowed_by_logic"] = self._has_input(INPUT_ALLOW_CHARGING)
        attributes["managed"] = bool(self.details.get("manager"))
        return {**super().extra_state_attributes, **attributes}

    async def async_set_mode(self, mode: str) -> None:
        """Set the charging mode, by its name or ID."""
        if "mode" not in self.states:
            raise ServiceValidationError(f"{self.entity_id} has no charging mode")
        _, names, ids = build_mode_options_from_list(self._modes)
        mode = mode.strip()
        mode_id = ids.get(mode, _whole_number(mode))
        if mode_id not in names:
            known = ", ".join(f"{name} ({key})" for key, name in names.items())
            raise ServiceValidationError(f"{self.entity_id} has no charging mode '{mode}', give one of: {known}")
        self._send(CMD_SET_MODE.format(mode_id))

    async def async_set_limit(self, limit: float) -> None:
        """Set the limit of the manual mode in kW, which also activates this mode."""
        try:
            low, high = power_range(self.details)
        except ValueError:
            low = high = None
        if low is None or "limit" not in self.states:
            raise ServiceValidationError(f"{self.entity_id} has no limit that can be set")
        if not low <= limit <= high:
            raise ServiceValidationError(f"The limit of {self.entity_id} must be from {low:g} to {high:g} kW")
        self._send(CMD_MANUAL_LIMIT.format(round(limit, 2)))

    async def async_set_unplug_mode(self, mode: str) -> None:
        """Set the mode for when the vehicle is unplugged, by its name or ID."""
        if "modeUnplug" not in self.states:
            raise ServiceValidationError(f"{self.entity_id} has no mode for an unplugged vehicle")
        modes = self._unplug_modes()
        mode = mode.strip()
        ids = {name: mode_id for mode_id, name in reversed(modes.items())}
        mode_id = ids.get(mode, _whole_number(mode))
        if mode_id != KEEP_MODE_ID and mode_id not in modes:
            names = ", ".join(f"{name} ({key})" for key, name in modes.items())
            raise ServiceValidationError(
                f"{self.entity_id} has no charging mode '{mode}' for an unplugged vehicle. "
                f"Give 0 to keep the mode{f', or one of: {names}' if names else ''}"
            )
        self._send(CMD_UNPLUG_MODE.format(mode_id))

    def _handle_value(self, value) -> None:
        self._attr_is_on = _truthy(value)

    async def async_turn_on(self, **kwargs):
        self._send(CMD_ALLOW_ON)

    async def async_turn_off(self, **kwargs):
        self._send(CMD_ALLOW_OFF)


class LoxoneWallbox2Select(LoxoneWallbox2Entity, SelectEntity):
    """Charging mode (``mode`` state, ``setmode/<id>``)."""

    _attr_translation_key = "wallbox_mode"
    _state_key = "mode"
    _suffix = "mode"
    _label = "Charging mode"

    def __init__(self, control: dict):
        super().__init__(control)
        (
            self._attr_options,
            self._id_to_label,
            self._label_to_id,
        ) = build_mode_options(self.details)
        self._attr_current_option = None
        self._mode_id = None
        self._modes = self.details.get("modes") or []

    def _handle_value(self, value) -> None:
        try:
            self._mode_id = int(float(value))
        except (TypeError, ValueError):
            self._mode_id = None
        self._attr_current_option = self._id_to_label.get(self._mode_id)

    def _apply_modes(self, value) -> None:
        """Take the mode names from the pushed ``modes`` state.

        The structure file lists ``modes`` only under *Details*, not under
        *States*. The names are read from the pushed state here (observed on
        the 11 kW Wallbox Gen. 2 used for testing) and the ``details.modes``
        fallback in ``__init__`` stays in place for firmware that does not push it.
        """
        modes = parse_modes(value)
        if modes is None:
            _LOGGER.debug("Unusable wallbox modes state: %r", value)
            return
        _LOGGER.debug("Wallbox modes from the Miniserver: %s", modes)
        self._modes = merge_modes(self._modes, modes)
        (
            self._attr_options,
            self._id_to_label,
            self._label_to_id,
        ) = build_mode_options_from_list(self._modes)
        self._attr_current_option = self._id_to_label.get(self._mode_id)

    async def event_handler(self, e):
        """Follow the mode names first, then the active mode."""
        modes_uuid = self.states.get("modes")
        if modes_uuid and modes_uuid in e.data:
            self._apply_modes(e.data[modes_uuid])
            self.async_write_ha_state()
        await super().event_handler(e)

    @property
    def extra_state_attributes(self):
        return {
            **super().extra_state_attributes,
            "mode_id": self._mode_id,
            "modes": {str(k): v for k, v in self._id_to_label.items()},
        }

    async def async_select_option(self, option: str) -> None:
        mode_id = self._label_to_id.get(option)
        if mode_id is None:
            _LOGGER.warning(
                "Unknown mode '%s' for Loxone wallbox %s", option, self.name
            )
            return
        self._send(CMD_SET_MODE.format(mode_id))


class LoxoneWallbox2Number(LoxoneWallbox2Entity, NumberEntity):
    """Manual charging limit (``limit`` state, ``manualLimit/<kW>``).

    Setting a value also activates the manual mode (99) on the Miniserver, as
    described in the structure file.

    Unit: the structure file gives ``min``/``max`` as "allowed charging power"
    without a unit. kW is assumed and verified only on an 11 kW Wallbox Gen. 2;
    other models should be checked before relying on the value.
    """

    _state_key = "limit"
    _suffix = "manual-limit"
    _label = "Manual limit"

    _attr_device_class = NumberDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_mode = NumberMode.BOX

    def __init__(self, control: dict):
        super().__init__(control)
        self._attr_native_min_value, self._attr_native_max_value = power_range(self.details)
        self._attr_native_step = 0.1
        self._attr_native_value = None

    def _handle_value(self, value) -> None:
        try:
            self._attr_native_value = float(value)
        except (TypeError, ValueError):
            self._attr_native_value = None

    async def async_set_native_value(self, value: float) -> None:
        value = float(value)
        if not math.isfinite(value):
            _LOGGER.warning("Ignoring non-finite wallbox limit %r", value)
            return
        # Never leave the range the wallbox itself reports.
        value = min(max(value, self._attr_native_min_value),
                    self._attr_native_max_value)
        self._send(CMD_MANUAL_LIMIT.format(round(value, 2)))


class LoxoneWallbox2BinarySensor(LoxoneWallbox2Entity, BinarySensorEntity):
    """Read-only flag of the Wallbox2 control."""

    def __init__(self, control: dict, state_key, suffix, label,
                 device_class=None, diagnostic=False):
        # Instance values shadow the class attributes read by the base class.
        self._state_key = state_key
        self._suffix = suffix
        self._label = label
        super().__init__(control)
        self._attr_device_class = device_class
        if diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_is_on = None

    def _handle_value(self, value) -> None:
        self._attr_is_on = _truthy(value)


# state key, unique id suffix, label, device class, diagnostic
BINARY_SENSORS = (
    ("connected", "connected", "Vehicle connected", BinarySensorDeviceClass.PLUG, False),
    ("active", "charging", "Charging", BinarySensorDeviceClass.BATTERY_CHARGING, False),
    ("loadshed", "loadshed", "Load shedding", None, True),
    ("phaseSwitching", "phase-switching", "Phase switching", None, True),
)


def _build(factory, control: dict) -> list:
    """Run ``factory`` for one control; one broken wallbox must not take the
    whole platform down, so a failure is logged and the control skipped."""
    try:
        return factory(control)
    except Exception:  # noqa: BLE001
        _LOGGER.exception(
            "Could not set up Loxone wallbox %s", control.get("name")
        )
        return []


def switches_for(control: dict, currency: str | None = None) -> list[LoxoneWallbox2Switch]:
    """The charging-allowed switch of one Wallbox2 (the control is already resolved)."""
    if "enabled" not in (control.get("states") or {}):
        return []
    return _build(lambda c: [LoxoneWallbox2Switch(c, currency)], control)


def selects_for(control: dict) -> list[LoxoneWallbox2Select]:
    """The charging-mode select of one Wallbox2."""
    if "mode" not in (control.get("states") or {}):
        return []
    return _build(lambda c: [LoxoneWallbox2Select(c)], control)


def numbers_for(control: dict) -> list[LoxoneWallbox2Number]:
    """The limit entity needs the wallbox's own min/max; without a valid range
    it is not created, so no value can be sent that the wallbox never allowed."""
    if "limit" not in (control.get("states") or {}):
        return []
    return _build(lambda c: [LoxoneWallbox2Number(c)], control)


def binary_sensors_for(control: dict) -> list[LoxoneWallbox2BinarySensor]:
    """The state binary sensors of one Wallbox2."""
    states = control.get("states") or {}
    entities: list[LoxoneWallbox2BinarySensor] = []
    for state_key, suffix, label, device_class, diagnostic in BINARY_SENSORS:
        if state_key in states:
            entities += _build(
                lambda c, a=(state_key, suffix, label, device_class, diagnostic):
                [LoxoneWallbox2BinarySensor(c, *a)],
                control,
            )
    return entities
