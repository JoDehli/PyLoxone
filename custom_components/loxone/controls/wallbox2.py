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

Charging modes 1-5 can be edited (``updateMode/<id>/<limit>/<name>/<price>/<icon>``,
the other fields are sent with their current values): per configured mode a
limit (number, kW like ``manualLimit``; not when ``setByLogic``), a price
(number, when the mode has one) and a name (text). The structure file gives
the mode value in kWh; it is a charging power limit, read as kW. The switch
"Charging allowed" carries ``connected_inputs`` (``connectedInputs`` bits:
allow charging, vehicle connected, power, meter reading, charge active),
``ocpp`` (plugin name) and ``icon_id``.

``Wallbox`` (power and energy with ``actualFormat`` / ``totalFormat``, no
commands) is not in structure file 17.3 but sent by Miniservers; it gets
the two meter sensors.
"""

from __future__ import annotations

from typing import Any

from urllib.parse import quote

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.components.text import TextEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, Platform, UnitOfEnergy, UnitOfPower

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr

from ..const import DOMAIN
from ..helpers import get_or_create_device
from .base import ControlDef, ControlEntity, SetupContext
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


# --- Editing the charging modes (updateMode) ----------------------------------

CONFIGURABLE_MODES = range(1, 6)  # 99 (manual) cannot be renamed; its limit is manualLimit


def configured_modes(value: Any) -> dict[int, dict]:
    """The configurable modes (1-5) of a ``modes`` list, by id."""
    from ..wallbox2 import parse_modes

    modes = parse_modes(value) if not isinstance(value, list) else value
    result = {}
    for mode in modes or []:
        try:
            mode_id = int(mode.get("id"))
        except (AttributeError, TypeError, ValueError):
            continue
        if mode_id in CONFIGURABLE_MODES:
            result[mode_id] = mode
    return result


def update_mode_command(mode: dict, *, limit=None, name=None, price=None) -> str:
    """``updateMode/<id>/<limitValue>/<name>/<price>/<icon>``: the other fields keep their values.

    ``name`` is URI-encoded; ``price`` (14.5) and ``icon`` (17.3) are only sent
    when known.
    """
    def _num(value):
        value = number(value)
        return f"{value:g}" if value is not None else "0"

    current_limit = mode.get("value") if limit is None else limit
    if number(current_limit) is None:
        # Sending a made-up limit would overwrite the configured one.
        raise ValueError(f"the limit of charging mode {mode.get('id')} is not known yet")
    parts = [str(int(mode["id"])), _num(current_limit),
             quote(str((mode.get("name") or "") if name is None else name), safe="")]
    price = mode.get("price") if price is None else price
    icon = mode.get("icon")
    if price is not None or icon not in (None, ""):
        parts.append(_num(price))
    if icon not in (None, ""):
        parts.append(str(icon))
    return "updateMode/" + "/".join(parts)


class WallboxModeEntity(ControlEntity):
    """One field of a configurable charging mode (1-5).

    Follows the ``modes`` state (the Miniserver pushes the modes as JSON,
    see wallbox2.py) and starts from ``details.modes``.
    """

    _field = ""
    _label = ""

    def __init__(self, control: dict, mode_id: int) -> None:
        super().__init__(control, key=f"mode-{mode_id}-{self._field}", suffix=f"Mode {mode_id} {self._label}")
        self.mode_id = mode_id
        self._modes_uuid = (control.get("states") or {}).get("modes")
        self._charging_mode: dict = configured_modes((control.get("details") or {}).get("modes")).get(mode_id, {"id": mode_id})
        self._attr_entity_category = EntityCategory.CONFIG

    async def event_handler(self, e) -> None:
        if self._modes_uuid and self._modes_uuid in e.data:
            mode = configured_modes(e.data[self._modes_uuid]).get(self.mode_id)
            if mode is not None:
                self._charging_mode = mode
                self.async_write_ha_state()

    def _update(self, **changes) -> None:
        try:
            command = update_mode_command(self._charging_mode, **changes)
        except ValueError as err:
            raise HomeAssistantError(f"{self.name}: {err}") from err
        self.send(command)

    def _extra_attributes(self) -> dict[str, Any]:
        return {"mode_id": self.mode_id, "mode_name": (self._charging_mode.get("name") or "").strip() or None,
                "set_by_logic": bool(self._charging_mode.get("setByLogic"))}


class WallboxModeLimit(WallboxModeEntity, NumberEntity):
    """The charging limit of a mode. Not created when logic sets it (``setByLogic``)."""

    _field = "limit"
    _label = "limit"
    _attr_device_class = NumberDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_mode = NumberMode.BOX
    _attr_native_step = 0.1
    _attr_icon = "mdi:speedometer"

    def __init__(self, control: dict, mode_id: int) -> None:
        super().__init__(control, mode_id)
        details = control.get("details") or {}
        self._attr_native_min_value = number(details.get("min"))
        self._attr_native_max_value = number(details.get("max"))

    @property
    def native_value(self) -> float | None:
        return number(self._charging_mode.get("value"))

    async def async_set_native_value(self, value: float) -> None:
        value = min(max(float(value), self._attr_native_min_value), self._attr_native_max_value)
        self._update(limit=round(value, 2))


class WallboxModePrice(WallboxModeEntity, NumberEntity):
    """The price per kWh of a mode (since 14.5)."""

    _field = "price"
    _label = "price"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0.0
    _attr_native_max_value = 1000.0
    _attr_native_step = 0.01
    _attr_icon = "mdi:cash"

    @property
    def native_value(self) -> float | None:
        return price(self._charging_mode.get("price"))

    async def async_set_native_value(self, value: float) -> None:
        self._update(price=round(float(value), 4))


class WallboxModeName(WallboxModeEntity, TextEntity):
    """The name of a mode; empty means unconfigured."""

    _field = "name"
    _label = "name"
    _attr_native_max = 64
    _attr_icon = "mdi:rename"

    @property
    def native_value(self) -> str | None:
        return self._charging_mode.get("name") or ""

    async def async_set_value(self, value: str) -> None:
        self._update(name=value)


def _mode_ids(control: dict) -> list[int]:
    return sorted(configured_modes((control.get("details") or {}).get("modes")))


def _valid_range(control: dict) -> bool:
    details = control.get("details") or {}
    low, high = number(details.get("min")), number(details.get("max"))
    return low is not None and high is not None and 0 <= low <= high


def _mode_numbers(control: dict) -> list:
    entities = []
    with_limits = _valid_range(control)  # never offer a limit outside what the wallbox allows
    for mode_id in _mode_ids(control):
        mode = configured_modes(control["details"]["modes"])[mode_id]
        if with_limits and not mode.get("setByLogic"):
            entities.append(WallboxModeLimit(control, mode_id))
        if "price" in mode:
            entities.append(WallboxModePrice(control, mode_id))
    return entities


def _text(control: dict, ctx: SetupContext) -> list:
    _write_device(control, ctx)
    return [WallboxModeName(control, mode_id) for mode_id in _mode_ids(control)]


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

    return numbers_for(control) + _mode_numbers(control)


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
    ControlDef(types=("Wallbox2",), platform=Platform.TEXT, factory=_text),
) + spec_controls(("Wallbox",), sensors=METER_SENSORS)
