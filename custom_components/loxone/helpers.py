# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""
Helper functions

For more details about this component, please refer to the documentation at
https://home-assistant.io/components/loxone/
"""

import datetime
import json
import re

from .const import DOMAIN, cfmt
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.const import UnitOfTemperature
from homeassistant.util import dt as dt_util

# msInfo.tempUnit in the structure file: 0 = °C, 1 = °F
MS_TEMP_UNITS = {0: UnitOfTemperature.CELSIUS, 1: UnitOfTemperature.FAHRENHEIT}

_COLOR_RE = re.compile(r"^\s*(hsv|temp)\s*\(([^()]*)\)\s*$")


def parse_lox_json(text):
    """Parse a JSON text state (e.g. ``moodList``, ``activeMoods``).

    Miniserver data is never evaluated as Python code. Raises
    ``ValueError`` if ``text`` is not valid JSON.
    """
    return json.loads(text)


def parse_loxone_state_code(value: object) -> int | None:
    """Return an integer code from a native value-table entry."""
    if type(value) is int:
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def parse_lox_color(text: str) -> tuple[str, list[int | float]]:
    """Parse ``hsv(h,s,v)`` / ``temp(brightness,kelvin)`` color states.

    Returns the kind (``"hsv"`` or ``"temp"``) and the numbers.
    Raises ``ValueError`` for anything else.
    """
    match = _COLOR_RE.match(text)
    if match is None:
        raise ValueError(f"Not a Loxone color: {text!r}")
    numbers = json.loads(f"[{match.group(2)}]")
    if not numbers or not all(
        isinstance(n, (int, float)) and not isinstance(n, bool) for n in numbers
    ):
        raise ValueError(f"Not a Loxone color: {text!r}")
    return match.group(1), numbers


LOCKED_BY = {1: "visualisation", 2: "logic"}


def parse_control_lock(value) -> tuple[int, str]:
    """Decode a control's ``jLocked`` state into ``(locked, reason)``.

    Structure file v16, "Locking controls": a text state holding JSON
    ``{"locked": 0|1|2, "reason": "..."}`` (0 = not locked, 1 = by the
    visualisation, 2 = by logic); an empty string means not locked. A
    plain number is accepted as the ``locked`` value. ``locked`` 0 with a
    reason counts as locked by logic, as in the Loxone app. Anything unreadable
    reads as not locked, so a parse problem never blocks a control.
    """
    if value is None or value == "":
        return 0, ""
    if isinstance(value, (int, float)):
        return (int(value) if int(value) in (0, 1, 2) else 0), ""
    if isinstance(value, str):
        try:
            data = json.loads(value)
        except ValueError:
            return 0, ""
        if isinstance(data, dict):
            try:
                locked = int(data.get("locked", 0))
            except (TypeError, ValueError):
                locked = 0
            reason = data.get("reason")
            reason = reason if isinstance(reason, str) else ""
            if reason and data.get("locked") == 0:
                locked = 2
            return (locked if locked in (0, 1, 2) else 0), reason
        if isinstance(data, (int, float)):
            return parse_control_lock(data)
    return 0, ""

# Initialize a device registry
device_registry = {}

def get_device(device_uuid, default = None):
    return device_registry.get(device_uuid, default)

def forget_devices(device_uuids):
    """Drop cached devices, so that the next setup uses their current names."""
    for device_uuid in device_uuids:
        device_registry.pop(device_uuid, None)

def get_or_create_device(device_uuid, device_name, device_type, device_room):
    if device_uuid not in device_registry:
        device_registry[device_uuid] = {
            "identifiers": {(DOMAIN, device_uuid)},
            "name": device_name,
            "manufacturer": "Loxone",
            "model": device_type,
            "suggested_area": device_room,
        }
    # DeviceInfo, not the stored dict: Home Assistant compares device info as a
    # dataclass, and passing a mapping is deprecated.
    return DeviceInfo(**device_registry[device_uuid])


def map_range(value, in_min, in_max, out_min, out_max):
    """Map value from [in_min, in_max] to [out_min, out_max].

    An empty input range (in_min == in_max) has no defined mapping, so out_min
    is returned instead of dividing by zero.
    """
    if in_max == in_min:
        return out_min
    return out_min + (((value - in_min) / (in_max - in_min)) * (out_max - out_min))


def hass_to_lox(level):
    """Convert the given HASS light level (0-255) to Loxone (0.0-100.0)."""
    return (level * 100.0) / 255.0


def dimmer_range(min_v, max_v) -> tuple[float, float]:
    """The range of a dimmer's position, the way the Loxone app reads it.

    ``min`` and ``max`` are states of the control and default to 0 and 100
    while unknown (an EIBDimmer has neither).
    """
    if not isinstance(min_v, (int, float)):
        min_v = 0.0
    if not isinstance(max_v, (int, float)) or max_v <= min_v:
        max_v = 100.0
    if max_v <= min_v:
        min_v = 0.0
    return min_v, max_v


def hass_to_lox_position(level, min_v=0.0, max_v=100.0):
    """Convert a HASS light level (0-255) to a dimmer position.

    The level is taken as a whole percentage of the dimmer's range. Any level
    above 0 stays at least 1 %, because position 0 turns the dimmer off.
    """
    if level <= 0:
        return 0
    min_v, max_v = dimmer_range(min_v, max_v)
    percent = max(1, round(hass_to_lox(level)))
    position = round(min_v + percent * (max_v - min_v) / 100, 3)
    return int(position) if position == int(position) else position


def lox_to_hass(lox_val):
    """Convert the given Loxone (0.0-100.0) light level to HASS (0-255)."""
    return (lox_val / 100.0) * 255.0


def lox2lox_mapped(x, min_v, max_v):
    if x <= min_v:
        return 0
    if x >= max_v:
        return max_v
    return x


def lox2hass_mapped(x, min_v=0.0, max_v=100.0):
    """Convert a dimmer position to a HASS light level (0-255).

    ``min_v``..``max_v`` is 0-100 %, e.g. position 7 of 0-10 is 70 %. Only
    position 0 is off; any other position is at least level 1.
    """
    if x <= 0:
        return 0
    min_v, max_v = dimmer_range(min_v, max_v)
    return min(255.0, max(1.0, map_range(x, min_v, max_v, 0.0, 255.0)))


# def to_hass_color_temp(temp: float):
#     """Linear interpolation between Loxone values from 2700 to 6500"""
#     return np.interp(temp, [2700, 6500], [500, 153])
#
#
# def to_loxone_color_temp(temp: float):
#     """Linear interpolation between HASS values from 153 to 500"""
#     return np.interp(temp, [153, 500], [6500, 2700])


def to_hass_color_temp(temp: float):
    """Linear interpolation between Loxone values from 2700 to 6500"""
    if temp <= 2700:
        return 500
    if temp >= 6500:
        return 153
    return 500 + (temp - 2700) * (153 - 500) / (6500 - 2700)


def to_loxone_color_temp(temp: float):
    """Linear interpolation between HASS values from 153 to 500"""
    if temp <= 153:
        return 6500
    if temp >= 500:
        return 2700
    return 6500 + (temp - 153) * (2700 - 6500) / (500 - 153)


def get_room_name_from_room_uuid(lox_config: dict, room_uuid: str):
    if "rooms" in lox_config:
        if room_uuid in lox_config["rooms"]:
            return lox_config["rooms"][room_uuid]["name"]

    return ""


def get_cat_name_from_cat_uuid(lox_config: dict, cat_uuid: str):
    if "cats" in lox_config:
        if cat_uuid in lox_config["cats"]:
            return lox_config["cats"][cat_uuid]["name"]
    return ""


def add_room_and_cat_to_value_values(loxconfig: dict, sensor: dict):
    """Return a copy of ``sensor`` with room and category names instead of UUIDs.

    The input is not changed: the structure dict is shared by all platforms,
    and converting it in place would blank the room for the second platform
    that reads the same control.
    """
    return {
        **sensor,
        "room": get_room_name_from_room_uuid(loxconfig, sensor.get("room", "")),
        "cat": get_cat_name_from_cat_uuid(loxconfig, sensor.get("cat", "")),
    }


def get_miniserver_type(t):
    if t == 0:
        return "Miniserver (Gen 1)"
    elif t == 1:
        return "Miniserver Go (Gen 1)"
    elif t == 2:
        return "Miniserver (Gen 2)"
    elif t == 3:
        return "Miniserver Go (Gen 2)"
    elif t == 4:
        return "Miniserver Compact"
    return "Unknown type"


def get_all(json_data, name):
    """Return all controls whose type is ``name`` (or one of the types in a list).

    Missing ``controls`` sections and controls without a ``type`` are skipped
    instead of raising a KeyError.
    """
    types = name if isinstance(name, list) else [name]
    controls = (json_data or {}).get("controls") or {}
    return [
        control
        for control in controls.values()
        if isinstance(control, dict) and control.get("type") in types
    ]


def clean_unit(lox_format):
    """Extract the unit string from a Loxone format specifier like '%.1f °C'."""
    search = re.search(cfmt, lox_format, flags=re.X)
    if search:
        unit = lox_format.replace(search.group(0).strip(), "").strip()
        if unit == "%%":
            unit = "%"
        return unit
    return lox_format


def temperature_unit_from_format(
    format_str: str | None, ms_temp_unit: int | None = None, hass=None
) -> str:
    """Temperature unit from a Loxone format string such as ``%.1f°F``.

    The Miniserver sends temperatures in the unit set in Loxone Config;
    the format string usually carries it. Room controllers often use a bare
    degree sign (``%.1f°``), which says nothing about the unit. Then use the
    Miniserver's own unit (``msInfo.tempUnit``), then Home Assistant's unit
    system for firmware that does not send it, and Celsius as last resort.
    """
    if format_str:
        if "F" in format_str:
            return UnitOfTemperature.FAHRENHEIT
        if "C" in format_str:
            return UnitOfTemperature.CELSIUS
    if ms_temp_unit in MS_TEMP_UNITS:
        return MS_TEMP_UNITS[ms_temp_unit]
    if hass is not None:
        return hass.config.units.temperature_unit
    return UnitOfTemperature.CELSIUS


# The Loxone epoch is UTC. It must be timezone-aware: a naive datetime's
# .timestamp() uses the host's local time zone.
LOXONE_EPOCH = datetime.datetime(2009, 1, 1, tzinfo=datetime.timezone.utc)

def is_placeholder_value_table(message: dict, text_uuids: set) -> bool:
    """Tell whether ``message`` is a Miniserver placeholder value table (#613).

    While a program starts, the Miniserver sends value tables in which every
    state is 0.0, text states included. ``text_uuids`` collects every UUID
    that has arrived as text so far (kept per config entry, filled here).
    A message is a placeholder only if it holds such a UUID as a non-text
    value and every value in it is exactly 0.0. A real all-zero table has no
    text UUID, so it passes; the worst case is the previous behaviour.
    """
    text_uuids.update(k for k, v in message.items() if isinstance(v, str))
    if not any(k in text_uuids and not isinstance(v, str) for k, v in message.items()):
        return False
    return all(not isinstance(v, str) and v == 0 for v in message.values())


def get_datetime_from_loxone(timestamp: float):
    timestamp /= 1000
    timestamp += LOXONE_EPOCH.timestamp()
    return dt_util.utc_from_timestamp(timestamp)


# What the Loxone app takes as the maximum when ``hasHistory`` is ``true``.
DEFAULT_HISTORY_MAX_ENTRIES = 20


def history_max_entries(details: dict | None) -> int | None:
    """The most entries the activity log of a control can have.

    ``details.hasHistory`` is this maximum, not the number of entries, or
    ``true``. ``None`` if it is missing or 0: the control has no log.
    """
    value = (details or {}).get("hasHistory")
    if value is True:
        return DEFAULT_HISTORY_MAX_ENTRIES
    try:
        maximum = int(value or 0)
    except (TypeError, ValueError):
        return None
    return maximum if maximum > 0 else None


def digital_input_choices(lox_config: dict) -> list[tuple[str, str]]:
    """Uuid and label of every ``InfoOnlyDigital``, sorted by label.

    The label has the room and Loxone's own text for 1, as only that tells a
    user which way round the input is: ``Window (Bath): 1 = Closed``.
    """
    choices = []
    for control in (lox_config.get("controls") or {}).values():
        if control.get("type") != "InfoOnlyDigital" or not control.get("uuidAction"):
            continue
        label = str(control.get("name", ""))
        if room := get_room_name_from_room_uuid(lox_config, control.get("room")):
            label += f" ({room})"
        text = (control.get("details") or {}).get("text")
        if isinstance(text, dict) and text.get("on"):
            label += f": 1 = {text['on']}"
        choices.append((control["uuidAction"], label))
    return sorted(choices, key=lambda choice: choice[1].casefold())


# Device classes a keyword rule must not set: their state is not a number
# with a unit, so a Loxone analog value can never fit them.
_NON_NUMERIC_DEVICE_CLASSES = frozenset({"date", "enum", "timestamp"})


def parse_sensor_keyword_rules(text: str | None) -> list[tuple[str, str]]:
    """Parse the sensor keyword option into ``(keyword, device_class)`` pairs.

    One rule per line or comma separated, each ``keyword=device_class``,
    e.g. ``feuchte=humidity, druck=pressure``. Keywords are matched case
    insensitive against the sensor name and category; ``room/keyword`` only
    applies in that room, and ``*`` stands for any text. Empty entries are
    skipped. Raises ``ValueError`` naming the first invalid rule.
    """
    from homeassistant.components.sensor import SensorDeviceClass

    valid = {dc.value for dc in SensorDeviceClass} - _NON_NUMERIC_DEVICE_CLASSES
    rules: list[tuple[str, str]] = []
    for raw in re.split(r"[,\n;]", text or ""):
        entry = raw.strip()
        if not entry:
            continue
        keyword, sep, device_class = entry.partition("=")
        keyword = keyword.strip().lower()
        device_class = device_class.strip().lower()
        # "keller/" or "/raumklima": one side of a room rule is missing.
        incomplete = not keyword or keyword.startswith("/") or keyword.endswith("/")
        if not sep or incomplete or device_class not in valid:
            raise ValueError(entry)
        rules.append((keyword, device_class))
    return rules
