"""Energy manager Gen. 2 (EnergyManager2), structure file 17.3 "EnergyManager2".

Details: ``MinSocLocked``, ``MaxSpwrLocked`` (parameter driven by logic),
``HasSsoc``, ``HasSpwr``. States: ``Gpwr``, ``Spwr``, ``Ppwr`` (kW), ``Ssoc``,
``MinSoc`` (%), ``MaxSpwr`` (kW), ``loads`` (JSON array, per load ``prio``,
``id``, ``name``, ``uuid``, ``pwr``, ``ppwr``, ``hasActual``, ``active``,
``activatedManually``, ``deactivatedManually``, ``minimumActiveUntil``,
``activeDueToDailyRuntime``).

Commands used: ``manage``, ``setMinSoc/{value}``, ``setMaxSpwr/{value}``
(numbers, only when the parameter is not locked; a locked parameter is a
sensor). The loads are only known from the ``loads`` state, not from the
structure, so they are one sensor (number of active loads) with the loads
as an attribute. Actions on that sensor: ``loxone.set_energy_manager_load``
(``{uuid}/activate`` and ``{uuid}/deactivate``: until midnight;
``{uuid}/automatic``) and ``loxone.set_energy_manager_load_order``
(``order/{uuid},{uuid},...``, highest priority first; every load once). A
load is given by its name, uuid or id. Not used: the expert-mode editing
(``{uuid}/edit/...``) and ``getStorageSettingDescriptions`` (requests).
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, Platform, UnitOfPower
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .base import SetupContext
from .spec import (ButtonSpec, NumberSpec, SensorSpec, SpecSensor, build_spec_entities, json_value,
                   spec_controls)

LOAD_ACTIONS = ("activate", "deactivate", "automatic")


def _detail(name: str, default: bool):
    return lambda control: bool((control.get("details") or {}).get(name, default))


def _not(check):
    return lambda control: not check(control)


def _loads(value: Any) -> list[dict]:
    decoded = json_value(value)
    return [load for load in decoded if isinstance(load, dict)] if isinstance(decoded, list) else []


def _power(key: str, state: str, name: str, **kw) -> SensorSpec:
    return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.POWER,
                      unit=UnitOfPower.KILO_WATT, state_class=SensorStateClass.MEASUREMENT, **kw)


LOADS = SensorSpec(key="loads", state="loads", name="Active loads", state_class=SensorStateClass.MEASUREMENT,
                   value=lambda v: sum(1 for load in _loads(v) if load.get("active")),
                   attributes=lambda v, c: {"loads": _loads(v)}, icon="mdi:format-list-checks")


class LoadsSensor(SpecSensor):
    """The active loads; the per-load actions."""

    def _load_uuid(self, load: str) -> str:
        wanted = str(load).strip()
        for item in _loads(self._raw):
            if wanted in (str(item.get("uuid")), str(item.get("name")), str(item.get("id"))):
                if item.get("uuid"):
                    return str(item["uuid"])
        raise ServiceValidationError(f"{self.entity_id} has no load {load!r}")

    def set_load(self, load: str, action: str) -> None:
        self.send(f"{self._load_uuid(load)}/{action}")

    def set_load_order(self, loads: list[str]) -> None:
        uuids = [self._load_uuid(load) for load in loads]
        known = {str(item["uuid"]) for item in _loads(self._raw) if item.get("uuid")}
        if len(set(uuids)) != len(uuids) or set(uuids) != known:
            raise ServiceValidationError("Give every load exactly once, highest priority first")
        self.send("order/" + ",".join(uuids))


ACTIONS = {
    "set_energy_manager_load": (
        {vol.Required("load"): cv.string, vol.Required("action"): vol.In(list(LOAD_ACTIONS))},
        "set_load",
    ),
    "set_energy_manager_load_order": ({vol.Required("loads"): vol.All(cv.ensure_list, [cv.string])},
                                      "set_load_order"),
}


async def async_handle_action(entity: Any, call, method: str, fields: list[str]) -> None:
    """Registered for the whole sensor platform: other sensors get a clear error."""
    if not isinstance(entity, LoadsSensor):
        raise ServiceValidationError(f"{entity.entity_id} is not the Active loads sensor of a Loxone energy manager")
    getattr(entity, method)(**{name: call.data[name] for name in fields if name in call.data})


def _loads_sensor(control: dict, ctx: SetupContext) -> list:
    return build_spec_entities(control, (LOADS,), LoadsSensor)


MIN_SOC_LOCKED = _detail("MinSocLocked", False)
MAX_SPWR_LOCKED = _detail("MaxSpwrLocked", False)

CONTROLS = spec_controls(
    ("EnergyManager2",),
    sensors=(
        _power("grid-power", "Gpwr", "Grid power"),
        _power("production-power", "Ppwr", "Production power"),
        _power("storage-power", "Spwr", "Storage power", when=_detail("HasSpwr", True)),
        SensorSpec(key="storage-soc", state="Ssoc", name="Storage state of charge",
                   device_class=SensorDeviceClass.BATTERY, unit=PERCENTAGE,
                   state_class=SensorStateClass.MEASUREMENT, when=_detail("HasSsoc", True)),
        SensorSpec(key="min-soc", state="MinSoc", name="Minimum state of charge", unit=PERCENTAGE,
                   category=EntityCategory.DIAGNOSTIC, when=MIN_SOC_LOCKED),
        _power("max-storage-power", "MaxSpwr", "Maximum storage power", category=EntityCategory.DIAGNOSTIC,
               when=MAX_SPWR_LOCKED),
    ),
    extra={Platform.SENSOR: _loads_sensor},
    numbers=(
        NumberSpec(key="min-soc", state="MinSoc", name="Minimum state of charge", command="setMinSoc/{value}",
                   min=0, max=100, step=1, unit=PERCENTAGE, mode=NumberMode.BOX, category=EntityCategory.CONFIG,
                   when=_not(MIN_SOC_LOCKED), icon="mdi:battery-arrow-down"),
        NumberSpec(key="max-storage-power", state="MaxSpwr", name="Maximum storage power",
                   command="setMaxSpwr/{value}", min=0, max=100, step=0.1, unit=UnitOfPower.KILO_WATT,
                   device_class=NumberDeviceClass.POWER, mode=NumberMode.BOX, category=EntityCategory.CONFIG,
                   when=_not(MAX_SPWR_LOCKED)),
    ),
    buttons=(ButtonSpec(key="manage", command="manage", name="Manage now", icon="mdi:refresh"),),
)
