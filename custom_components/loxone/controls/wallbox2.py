"""Wallbox Gen. 2 (Wallbox2): switch, select, number and binary sensors per wallbox.

The per-control builders and the entity classes stay in wallbox2.py; the
factories import them lazily.

Structure file 17.3 also gives (spec entities here): the meter part
(``actual`` power, ``total`` energy, formats ``actualFormat`` /
``totalFormat``), the charging ``session`` (JSON: energy, power, connect /
disconnect / start, user, price), ``pricePerkWh`` and ``pricePerHour``
(-1337 = no price), ``limitedBy`` (limit bits of the Wallbox Manager),
``temporaryLimitation`` (0 none, 1 blocked, 2 reduced, 3 above limit),
``priority`` and the mode after unplugging (``modeUnplug``,
``modeUnplug/<0-5>``). A wallbox with ``manager`` (the uuid of its
WallboxManager) gets its device below the manager's device.

``Wallbox`` (power and energy with ``actualFormat`` / ``totalFormat``, no
commands) is not in structure file 17.3 but sent by Miniservers; it gets
the two meter sensors.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, Platform, UnitOfEnergy, UnitOfPower

from homeassistant.helpers import device_registry as dr

from ..const import DOMAIN
from ..helpers import get_or_create_device
from .base import ControlDef, SetupContext
from .spec import (BinarySpec, SelectSpec, SensorSpec, SpecBinarySensor,
                   SpecSelect, SpecSensor, build_spec_entities, integer,
                   json_value, mapped, number, spec_controls, unit_from_format,
                   unix_time)
from .wallbox_manager import limit_reasons

NO_PRICE = -1337  # structure file 15.1: no price identifier
TEMPORARY_LIMITATIONS = {0: "none", 1: "blocked", 2: "reduced", 3: "above_limit"}


def _unit(key: str, default: str):
    from_format = unit_from_format(key)
    return lambda control: from_format(control) or default


def price(value: Any) -> float | None:
    """A price; ``None`` for the "no price" marker -1337."""
    value = number(value)
    return None if value is None or value == NO_PRICE else value


def _session(value: Any) -> dict:
    decoded = json_value(value)
    return decoded if isinstance(decoded, dict) else {}


def session_energy(value: Any) -> float | None:
    return number(_session(value).get("energy"))


def session_attributes(value: Any, control: dict) -> dict:
    session = _session(value)
    attributes = {}
    for key in ("connect", "disconnect", "start"):
        stamp = integer(session.get(key))
        moment = unix_time(stamp) if stamp else None
        attributes[key] = moment.isoformat() if moment else None
    attributes["power"] = number(session.get("power"))
    attributes["user"] = session.get("user")
    attributes["price"] = price(session.get("price"))
    if "extAuthority" in session:
        attributes["authorised_by"] = session.get("extAuthority")
    return attributes


def _limited_by(value: Any) -> str | None:
    reasons = limit_reasons(value)
    return None if reasons is None else (", ".join(reasons) or "none")


def unplug_options(control: dict) -> dict[int, str]:
    """``modeUnplug``: 0 keeps the mode, 1-5 the configured modes (not manual)."""
    options = {0: "Keep current mode"}
    for mode in (control.get("details") or {}).get("modes") or []:
        try:
            mode_id = int(mode.get("id"))
        except (AttributeError, TypeError, ValueError):
            continue
        if 1 <= mode_id <= 5:
            options[mode_id] = (mode.get("name") or "").strip() or f"Mode {mode_id}"
    return options


METER_SENSORS = (
    SensorSpec(key="power", state="actual", name="Power", device_class=SensorDeviceClass.POWER,
               unit_fn=_unit("actualFormat", UnitOfPower.KILO_WATT), state_class=SensorStateClass.MEASUREMENT,
               icon="mdi:ev-station"),
    SensorSpec(key="energy", state="total", name="Energy", device_class=SensorDeviceClass.ENERGY,
               unit_fn=_unit("totalFormat", UnitOfEnergy.KILO_WATT_HOUR),
               state_class=SensorStateClass.TOTAL_INCREASING),
)

SENSORS = (
    *METER_SENSORS,
    SensorSpec(key="session-energy", state="session", name="Session energy", device_class=SensorDeviceClass.ENERGY,
               unit=UnitOfEnergy.KILO_WATT_HOUR, state_class=SensorStateClass.TOTAL, value=session_energy,
               attributes=session_attributes, icon="mdi:car-electric"),
    SensorSpec(key="price-kwh", state="pricePerkWh", name="Price per kWh", value=price, icon="mdi:cash",
               category=EntityCategory.DIAGNOSTIC),
    SensorSpec(key="price-hour", state="pricePerHour", name="Price per hour", value=price, icon="mdi:cash-clock",
               category=EntityCategory.DIAGNOSTIC),
    SensorSpec(key="limited-by", state="limitedBy", name="Limited by", value=_limited_by,
               icon="mdi:speedometer-slow", attributes=lambda v, c: {"reasons": limit_reasons(v)}),
    SensorSpec(key="temporary-limitation", state="temporaryLimitation", name="Temporary limitation",
               device_class=SensorDeviceClass.ENUM, options=list(TEMPORARY_LIMITATIONS.values()),
               value=mapped(TEMPORARY_LIMITATIONS), category=EntityCategory.DIAGNOSTIC),
)

BINARY_SENSORS = (
    BinarySpec(key="priority", state="priority", name="Priority", icon="mdi:priority-high"),
)

SELECTS = (
    SelectSpec(key="mode-unplug", state="modeUnplug", name="Mode after unplugging", command="modeUnplug/{value}",
               options_fn=unplug_options, icon="mdi:power-plug-off", category=EntityCategory.CONFIG),
)


def manager_of(control: dict, loxconfig: dict | None) -> dict | None:
    """The WallboxManager control that manages this wallbox (details ``manager``)."""
    uuid = (control.get("details") or {}).get("manager")
    manager = ((loxconfig or {}).get("controls") or {}).get(uuid) if uuid else None
    return manager if isinstance(manager, dict) and manager.get("type") == "WallboxManager" else None


def _write_device(control: dict, ctx: SetupContext) -> None:
    """Put the wallbox's device below its Wallbox Manager's device.

    Every Wallbox2 factory calls this first: the device cache keeps what is
    written first, and the platforms are set up in no fixed order. The
    manager's device is created here too, because Home Assistant resolves
    ``via_device`` when it creates the wallbox's device.
    """
    manager = manager_of(control, ctx.loxconfig)
    if manager is None:
        return
    rooms = (ctx.loxconfig or {}).get("rooms") or {}
    room = (rooms.get(manager.get("room")) or {}).get("name", "")
    if ctx.hass is not None and getattr(ctx.config_entry, "entry_id", None):
        dr.async_get(ctx.hass).async_get_or_create(
            config_entry_id=ctx.config_entry.entry_id,
            identifiers={(DOMAIN, manager["uuidAction"])},
            name=manager.get("name") or None,
            manufacturer="Loxone",
            model="WallboxManager",
            suggested_area=room or None,
        )
    get_or_create_device(control["uuidAction"], control.get("name", "Wallbox"), "Wallbox2", control.get("room", ""),
                         via_device=manager["uuidAction"])


def _switch(control: dict, ctx: SetupContext) -> list:
    _write_device(control, ctx)
    from ..wallbox2 import switches_for

    return switches_for(control)


def _select(control: dict, ctx: SetupContext) -> list:
    _write_device(control, ctx)
    from ..wallbox2 import selects_for

    return selects_for(control) + build_spec_entities(control, SELECTS, SpecSelect)


def _number(control: dict, ctx: SetupContext) -> list:
    _write_device(control, ctx)
    from ..wallbox2 import numbers_for

    return numbers_for(control)


def _binary_sensor(control: dict, ctx: SetupContext) -> list:
    _write_device(control, ctx)
    from ..wallbox2 import binary_sensors_for

    return binary_sensors_for(control) + build_spec_entities(control, BINARY_SENSORS, SpecBinarySensor)


def _sensor(control: dict, ctx: SetupContext) -> list:
    _write_device(control, ctx)
    return build_spec_entities(control, SENSORS, SpecSensor)


CONTROLS = (
    ControlDef(types=("Wallbox2",), platform=Platform.SWITCH, factory=_switch),
    ControlDef(types=("Wallbox2",), platform=Platform.SELECT, factory=_select),
    ControlDef(types=("Wallbox2",), platform=Platform.NUMBER, factory=_number),
    ControlDef(types=("Wallbox2",), platform=Platform.BINARY_SENSOR, factory=_binary_sensor),
    ControlDef(types=("Wallbox2",), platform=Platform.SENSOR, factory=_sensor),
) + spec_controls(("Wallbox",), sensors=METER_SENSORS)
