"""Energy flow monitor, structure file 17.3 "EnergyFlowMonitor".

The section is called EnergyFlowMonitor; the text and the Loxone app call the
block EFM. Both type names are registered (the JSON type of a real block is
not confirmed here).

Details: ``nodes`` (root nodes carry ``title`` and ``actualEfmState``, the
name of their live state), ``actualFormat`` (unit of the power values).
States: ``Ppwr``, ``Gpwr``, ``Spwr`` (power, unit from ``actualFormat``),
``Pre``, ``Pri`` (export/import price per kWh), ``CO2`` (kg/kWh),
``actual0`` ... ``actualN`` (live value of the root nodes).

One sensor per root node with an ``actualEfmState``, named after the node.
Statistics (``getNodeValue``, ``get``) are requests, not states, and are not
used.
"""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import Platform

from .base import SetupContext
from .spec import SensorSpec, SpecSensor, build_spec_entities, spec_controls, unit_from_format

TYPES = ("EnergyFlowMonitor", "EFM")
POWER_UNITS = {"W", "kW", "MW"}

_actual_unit = unit_from_format("actualFormat")


def _power(key: str, state: str, name: str) -> SensorSpec:
    return SensorSpec(key=key, state=state, name=name, unit_fn=_actual_unit,
                      state_class=SensorStateClass.MEASUREMENT)


class FlowSensor(SpecSensor):
    """A power value: device class power only for a power unit."""

    def __init__(self, control: dict, spec: SensorSpec) -> None:
        super().__init__(control, spec)
        if self._attr_native_unit_of_measurement in POWER_UNITS:
            self._attr_device_class = SensorDeviceClass.POWER


POWER_SPECS = (
    _power("production-power", "Ppwr", "Production power"),
    _power("grid-power", "Gpwr", "Grid power"),
    _power("storage-power", "Spwr", "Storage power"),
)


def _sensors(control: dict, ctx: SetupContext) -> list:
    specs = list(POWER_SPECS)
    for node in (control.get("details") or {}).get("nodes") or []:
        if isinstance(node, dict) and node.get("actualEfmState"):
            state = node["actualEfmState"]
            specs.append(_power(state.lower(), state, node.get("title") or state))
    return build_spec_entities(control, specs, FlowSensor)


CONTROLS = spec_controls(
    TYPES,
    sensors=(
        SensorSpec(key="export-price", state="Pre", name="Export price", state_class=SensorStateClass.MEASUREMENT,
                   icon="mdi:cash-plus"),
        SensorSpec(key="import-price", state="Pri", name="Import price", state_class=SensorStateClass.MEASUREMENT,
                   icon="mdi:cash-minus"),
        SensorSpec(key="co2", state="CO2", name="CO2 factor", unit="kg/kWh", icon="mdi:molecule-co2"),
    ),
    extra={Platform.SENSOR: _sensors},
)
