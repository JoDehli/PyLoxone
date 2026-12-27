"""Energy manager Gen. 1 (EnergyManager), structure file 17.3 "EnergyManager".

Details: ``loads`` (``id``, ``name``, ``minOnTime`` in seconds; 0 = no
trigger). States: ``currentPower`` (input AIp), ``currentBat`` (input AIb),
``loads`` (JSON: per load ``id``, ``isActive``, ``isPreparing``,
``activeUntil``, ``isWaitingforActivation``, ``isPermanentOn``).
Commands: ``trigger/{id}``, ``turnOn/{id}`` (permanent on), ``turnOff/{id}``.

Per load: a switch (``turnOn``/``turnOff``; on = ``isPermanentOn``), a
binary sensor "active" (``isActive``) and, with a ``minOnTime``, a trigger
button. The spec gives no unit for the inputs; ``currentPower`` is read as
kW like the Gen. 2 manager, ``currentBat`` without a unit.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import Platform, UnitOfPower

from .base import SetupContext
from .spec import (
    BinarySpec,
    ButtonSpec,
    SensorSpec,
    SpecBinarySensor,
    SpecButton,
    SpecSwitch,
    SwitchSpec,
    integer,
    json_value,
    spec_controls,
)


def configured_loads(control: dict) -> list[dict]:
    """Loads from the details with an integer ``id``, each id once."""
    result, seen = [], set()
    for load in (control.get("details") or {}).get("loads") or []:
        load_id = integer(load.get("id")) if isinstance(load, dict) else None
        if load_id is None or load_id in seen:
            continue
        seen.add(load_id)
        result.append({**load, "id": load_id})
    return result


def load_field(load_id: int, field: str):
    """Reads ``field`` of load ``load_id`` from the ``loads`` JSON state."""

    def read(value: Any) -> bool | None:
        for entry in json_value(value) or []:
            if isinstance(entry, dict) and integer(entry.get("id")) == load_id:
                return bool(entry.get(field))
        return None

    return read


def _load_name(load: dict) -> str:
    return load.get("name") or f"Load {load['id'] + 1}"


def _per_load(platform: Platform):
    def factory(control: dict, ctx: SetupContext) -> list:
        if not (control.get("states") or {}).get("loads"):
            return []
        entities = []
        for load in configured_loads(control):
            load_id, name = load["id"], _load_name(load)
            if platform is Platform.SWITCH:
                entities.append(SpecSwitch(control, SwitchSpec(
                    key=f"load-{load_id}", state="loads", name=name, on=f"turnOn/{load_id}",
                    off=f"turnOff/{load_id}", is_on=load_field(load_id, "isPermanentOn"), icon="mdi:power-plug")))
            elif platform is Platform.BINARY_SENSOR:
                entities.append(SpecBinarySensor(control, BinarySpec(
                    key=f"load-{load_id}-active", state="loads", name=f"{name} active",
                    device_class=BinarySensorDeviceClass.POWER, is_on=load_field(load_id, "isActive"))))
            elif integer(load.get("minOnTime")):
                entities.append(SpecButton(control, ButtonSpec(
                    key=f"load-{load_id}-trigger", command=f"trigger/{load_id}", name=f"{name} trigger",
                    icon="mdi:play")))
        return entities

    return factory


CONTROLS = spec_controls(
    ("EnergyManager",),
    sensors=(
        SensorSpec(key="current-power", state="currentPower", name="Power", device_class=SensorDeviceClass.POWER,
                   unit=UnitOfPower.KILO_WATT, state_class=SensorStateClass.MEASUREMENT),
        SensorSpec(key="current-battery", state="currentBat", name="Battery input",
                   state_class=SensorStateClass.MEASUREMENT, icon="mdi:battery"),
    ),
    extra={platform: _per_load(platform) for platform in (Platform.SWITCH, Platform.BINARY_SENSOR, Platform.BUTTON)},
)
