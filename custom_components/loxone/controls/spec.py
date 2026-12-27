"""Declarative entities for controls whose states and commands map 1:1.

Many Loxone blocks are a set of states plus a few commands. Instead of one
entity class per block, a control module describes them with specs:

    CONTROLS = spec_controls(
        ("Hourcounter",),
        sensors=(SensorSpec("total", "total", "Total", device_class=DURATION, ...),),
        binary_sensors=(BinarySpec("overdue", "overdue", "Overdue", ...),),
        buttons=(ButtonSpec("reset", "reset", "Reset"),),
    )

Rules:

* An entity whose spec names a ``state`` is only created when the control
  has that state (``control["states"][state]``). Firmware versions differ in
  the states they send, and a missing state would stay ``unknown`` forever.
* ``when(control)`` adds a condition on the details (e.g. ``hasVaporizer``).
* Unique ID: ``{uuidAction}`` for a spec with an empty ``key`` (the main
  entity), otherwise ``{uuidAction}-{key}`` (see the developer page
  "Unique IDs").
* Commands go to the control's own ``uuidAction``; for a sub-control that is
  the sub-control's uuid.

The value helpers (``number``, ``flag``, ``loxone_time``, ``json_value``) read
the raw values the Miniserver sends. They return ``None`` for anything they
cannot read, never raise.
"""

from __future__ import annotations

import datetime
import json
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.button import ButtonEntity
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory, Platform

from ..helpers import LOXONE_EPOCH, clean_unit, temperature_unit_from_format
from .base import ControlDef, ControlEntity, SetupContext

# --- Value helpers ------------------------------------------------------------


def number(value: Any) -> float | None:
    """A finite float, or None."""
    if isinstance(value, bool):
        return float(value)
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def integer(value: Any) -> int | None:
    """An int, or None."""
    result = number(value)
    return None if result is None else int(result)


def flag(value: Any) -> bool | None:
    """A Loxone digital value: a number (non-zero is on), bool or text."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "on"):
            return True
        if text in ("false", "off", ""):
            return False
    result = number(value)
    return None if result is None else result != 0


def text(value: Any) -> str | None:
    """A text state, capped at the 255 characters Home Assistant allows."""
    if value is None:
        return None
    return str(value)[:255]


def loxone_time(value: Any) -> datetime.datetime | None:
    """Seconds since 2009-01-01 UTC as a datetime; 0 and less mean "none"."""
    seconds = number(value)
    if seconds is None or seconds <= 0:
        return None
    return LOXONE_EPOCH + datetime.timedelta(seconds=seconds)


def unix_time(value: Any) -> datetime.datetime | None:
    """Unix seconds as a datetime; 0 and less mean "none"."""
    seconds = number(value)
    if seconds is None or seconds <= 0:
        return None
    return datetime.datetime.fromtimestamp(seconds, tz=datetime.UTC)


def json_value(value: Any) -> Any:
    """A text state that holds JSON, decoded; None if it does not parse."""
    if isinstance(value, (dict, list)):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return json.loads(value)
    except ValueError:
        return None


def mapped(options: Mapping[int, str]) -> Callable[[Any], str | None]:
    """Converter for an enum state: the number is looked up in ``options``."""

    def convert(value: Any) -> str | None:
        key = integer(value)
        return None if key is None else options.get(key)

    return convert


def unit_from_format(*keys: str) -> Callable[[dict], str | None]:
    """Unit from the first of the ``details`` format strings that is set."""

    def unit(control: dict) -> str | None:
        details = control.get("details") or {}
        for key in keys:
            if details.get(key):
                return clean_unit(details[key]) or None
        return None

    return unit


def temperature_unit(loxconfig: dict | None, format_str: str | None = None) -> str:
    """Unit of a temperature: from its format, else the Miniserver's ``tempUnit``.

    Blocks such as the sauna or the pool controller have no format for their
    temperatures; they use the unit set on the Miniserver (msInfo.tempUnit).
    """
    ms_unit = ((loxconfig or {}).get("msInfo") or {}).get("tempUnit")
    return temperature_unit_from_format(format_str, ms_unit)


# --- Specs ----------------------------------------------------------------------


@dataclass(frozen=True, kw_only=True)
class _Spec:
    key: str
    name: str
    icon: str | None = None
    category: EntityCategory | None = None
    enabled: bool = True
    when: Callable[[dict], bool] | None = field(default=None, compare=False)


@dataclass(frozen=True, kw_only=True)
class SensorSpec(_Spec):
    state: str
    device_class: Any = None
    unit: str | None = None
    unit_fn: Callable[[dict], str | None] | None = field(default=None, compare=False)
    state_class: Any = None
    value: Callable[[Any], Any] = field(default=number, compare=False)
    options: Sequence[str] | None = None
    attributes: Callable[[Any, dict], dict] | None = field(default=None, compare=False)


@dataclass(frozen=True, kw_only=True)
class BinarySpec(_Spec):
    state: str
    device_class: Any = None
    is_on: Callable[[Any], bool | None] = field(default=flag, compare=False)


def online(
    state: str,
    online_values: Iterable[int],
    *,
    key: str = "online",
    name: str = "Online",
    unknown: Iterable[int] = (),
    when: Callable[[dict], bool] | None = None,
) -> BinarySpec:
    """The diagnostic "Online" (connectivity) of a device that reports it.

    ``state`` is the control's online / device state; it is on for the
    values in ``online_values``, unknown for the values in ``unknown`` (e.g.
    "no device connected") and off for every other number.
    """
    on_values, unknown_values = frozenset(online_values), frozenset(unknown)

    def is_on(value: Any) -> bool | None:
        number_value = integer(value)
        if number_value is None or number_value in unknown_values:
            return None
        return number_value in on_values

    return BinarySpec(key=key, state=state, name=name, device_class=BinarySensorDeviceClass.CONNECTIVITY,
                      is_on=is_on, category=EntityCategory.DIAGNOSTIC, when=when)


@dataclass(frozen=True, kw_only=True)
class ButtonSpec(_Spec):
    command: str
    # Created only when the control has this state (for commands that only
    # make sense with a feature, e.g. a cover).
    state: str | None = None


@dataclass(frozen=True, kw_only=True)
class SwitchSpec(_Spec):
    state: str
    on: str
    off: str
    is_on: Callable[[Any], bool | None] = field(default=flag, compare=False)


@dataclass(frozen=True, kw_only=True)
class NumberSpec(_Spec):
    state: str
    # ``{value}`` is replaced by the new value, formatted by ``format_value``.
    command: str
    min: float = 0
    max: float = 100
    step: float = 1
    min_fn: Callable[[dict], float | None] | None = field(default=None, compare=False)
    max_fn: Callable[[dict], float | None] | None = field(default=None, compare=False)
    unit: str | None = None
    device_class: Any = None
    mode: NumberMode = NumberMode.AUTO
    value: Callable[[Any], float | None] = field(default=number, compare=False)


@dataclass(frozen=True, kw_only=True)
class SelectSpec(_Spec):
    state: str
    # ``{value}`` is replaced by the option's id.
    command: str
    options: Mapping[int, str] | None = None
    options_fn: Callable[[dict], Mapping[int, str]] | None = field(default=None, compare=False)


def _wanted(spec: _Spec, control: dict) -> bool:
    state = getattr(spec, "state", None)
    if state is not None and not (control.get("states") or {}).get(state):
        return False
    return spec.when is None or bool(spec.when(control))


# --- Entities -------------------------------------------------------------------


class SpecEntity(ControlEntity):
    """One state (and its commands) of a control, described by a spec."""

    def __init__(self, control: dict, spec: _Spec) -> None:
        # ``device_model``: the model another entity of the control already
        # gives the shared device (the first one wins, see get_or_create_device).
        super().__init__(control, key=spec.key or None, suffix=spec.name or None, icon=spec.icon,
                         model=control.get("device_model"))
        self.spec = spec
        self._state_uuid = (control.get("states") or {}).get(getattr(spec, "state", None) or "")
        self._raw: Any = None
        if spec.category is not None:
            self._attr_entity_category = spec.category
        if not spec.enabled:
            self._attr_entity_registry_enabled_default = False

    async def event_handler(self, e) -> None:
        if self._state_uuid and self._state_uuid in e.data:
            self._raw = e.data[self._state_uuid]
            self._update(self._raw)
            self.async_write_ha_state()

    def _update(self, raw: Any) -> None:
        """Convert a pushed value. Implemented by the platform classes."""

    def _extra_attributes(self) -> dict[str, Any]:
        attributes: dict[str, Any] = {}
        state = getattr(self.spec, "state", None)
        if state:
            attributes["state_key"] = state
        parent = self.control.get("parent")
        if parent:
            attributes["parent_uuid"] = parent.get("uuidAction")
            attributes["parent_type"] = parent.get("type")
        return attributes


class SpecSensor(SpecEntity, SensorEntity):
    spec: SensorSpec

    def __init__(self, control: dict, spec: SensorSpec) -> None:
        super().__init__(control, spec)
        self._attr_device_class = spec.device_class
        self._attr_state_class = spec.state_class
        self._attr_native_unit_of_measurement = spec.unit_fn(control) if spec.unit_fn else spec.unit
        if spec.options is not None:
            self._attr_options = list(spec.options)
        self._attr_native_value = None

    def _update(self, raw: Any) -> None:
        self._attr_native_value = self.spec.value(raw)

    def _extra_attributes(self) -> dict[str, Any]:
        attributes = super()._extra_attributes()
        if self.spec.attributes is not None and self._raw is not None:
            attributes.update(self.spec.attributes(self._raw, self.control) or {})
        return attributes


class SpecBinarySensor(SpecEntity, BinarySensorEntity):
    spec: BinarySpec

    def __init__(self, control: dict, spec: BinarySpec) -> None:
        super().__init__(control, spec)
        self._attr_device_class = spec.device_class
        self._attr_is_on = None

    def _update(self, raw: Any) -> None:
        self._attr_is_on = self.spec.is_on(raw)


class SpecButton(SpecEntity, ButtonEntity):
    spec: ButtonSpec

    async def async_press(self) -> None:
        self.send(self.spec.command)


class SpecSwitch(SpecEntity, SwitchEntity):
    spec: SwitchSpec

    def __init__(self, control: dict, spec: SwitchSpec) -> None:
        super().__init__(control, spec)
        self._attr_is_on = None

    def _update(self, raw: Any) -> None:
        self._attr_is_on = self.spec.is_on(raw)

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.send(self.spec.on)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.send(self.spec.off)


def format_value(value: float) -> str:
    """A number as the Miniserver expects it: no trailing ``.0``."""
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


class SpecNumber(SpecEntity, NumberEntity):
    spec: NumberSpec

    def __init__(self, control: dict, spec: NumberSpec) -> None:
        super().__init__(control, spec)
        minimum = spec.min_fn(control) if spec.min_fn else None
        maximum = spec.max_fn(control) if spec.max_fn else None
        self._attr_native_min_value = spec.min if minimum is None else minimum
        self._attr_native_max_value = spec.max if maximum is None else maximum
        self._attr_native_step = spec.step
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_device_class = spec.device_class
        self._attr_mode = spec.mode
        self._attr_native_value = None

    def _update(self, raw: Any) -> None:
        self._attr_native_value = self.spec.value(raw)

    async def async_set_native_value(self, value: float) -> None:
        self.send(self.spec.command.format(value=format_value(value)))


class SpecSelect(SpecEntity, SelectEntity):
    spec: SelectSpec

    def __init__(self, control: dict, spec: SelectSpec) -> None:
        super().__init__(control, spec)
        options = spec.options_fn(control) if spec.options_fn else spec.options
        self._ids: dict[int, str] = dict(options or {})
        self._attr_options = list(self._ids.values())
        self._attr_current_option = None

    def _update(self, raw: Any) -> None:
        key = integer(raw)
        self._attr_current_option = None if key is None else self._ids.get(key)

    async def async_select_option(self, option: str) -> None:
        for key, name in self._ids.items():
            if name == option:
                self.send(self.spec.command.format(value=key))
                return
        raise ValueError(f"Unknown option {option!r}")


# --- Registry glue ----------------------------------------------------------------

_PLATFORMS: tuple[tuple[str, Platform, type[SpecEntity]], ...] = (
    ("sensors", Platform.SENSOR, SpecSensor),
    ("binary_sensors", Platform.BINARY_SENSOR, SpecBinarySensor),
    ("buttons", Platform.BUTTON, SpecButton),
    ("switches", Platform.SWITCH, SpecSwitch),
    ("numbers", Platform.NUMBER, SpecNumber),
    ("selects", Platform.SELECT, SpecSelect),
)


def build_spec_entities(control: dict, specs: Iterable[_Spec], cls: type[SpecEntity]) -> list:
    """The entities of ``specs`` that apply to ``control``."""
    return [cls(control, spec) for spec in specs if _wanted(spec, control)]


def spec_controls(
    types: tuple[str, ...],
    *,
    subcontrols: bool = False,
    extra: Mapping[Platform, Callable[[dict, SetupContext], list]] | None = None,
    **specs: Sequence[_Spec],
) -> tuple[ControlDef, ...]:
    """``ControlDef``s for ``types``: one per platform that has specs.

    ``specs`` takes ``sensors``, ``binary_sensors``, ``buttons``,
    ``switches``, ``numbers`` and ``selects``. ``extra`` adds a hand-written
    factory for a platform (its entities come after the spec entities of that
    platform, if any).
    """
    unknown = set(specs) - {name for name, _, _ in _PLATFORMS}
    if unknown:
        raise TypeError(f"unknown spec groups: {sorted(unknown)}")
    extra = dict(extra or {})
    definitions = []
    for name, platform, cls in _PLATFORMS:
        group = tuple(specs.get(name) or ())
        custom = extra.pop(platform, None)
        if not group and custom is None:
            continue
        definitions.append(
            ControlDef(
                types=types,
                platform=platform,
                factory=_factory(group, cls, custom),
                subcontrols=subcontrols,
            )
        )
    for platform, custom in extra.items():
        definitions.append(
            ControlDef(types=types, platform=platform, factory=custom, subcontrols=subcontrols)
        )
    return tuple(definitions)


def _factory(group, cls, custom):
    def factory(control: dict, ctx: SetupContext) -> list:
        entities = build_spec_entities(control, group, cls)
        if custom is not None:
            entities.extend(custom(control, ctx))
        return entities

    return factory
