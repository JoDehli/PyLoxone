"""Pool controller (PoolController), structure file 17.3 "PoolController".

Works with an Aquastar Air valve. Entities follow the states the block has
and the ``has*`` details:

* sensors: water temperature (``tempActual``), target (``tempTarget``),
  ``waterLevel`` (unit ``waterLevelUnit``), ``custom1``/``custom2`` (name and
  unit from ``customName*``/``customUnit*``), ``coverPosition`` (0 open,
  1 closed, shown as % closed), ``remainingTime``, and enums for
  ``currentOpMode``, ``currentTempMode``, ``currentCycle``,
  ``valvePosition`` and ``error``
* binary sensors: ``tempModeCycleActive``, ``pump``, ``drainValve``,
  ``coverOpening``, ``coverClosing``, ``cycleAbortable``
* switches: ``eco/{0|1}``, ``pump/{0|1}``, ``approveHeating/{0|1}``
  (``hasHeating``), ``approveCooling/{0|1}`` (``hasCooling``),
  ``drainValve/{state}`` (spec: 0 = open, 1 = close), the digital swimming
  machine ``swimmingMachine/{0|1}``
* selects: ``operatingMode/{n}``, ``tempMode/{n}``, ``valvePos/{n}``
* numbers: ``targetTemp/{t}``, the analog swimming machine
  ``swimmingMachine/{0.0-1.0}``, the cycle times ``filterTime``,
  ``backwashTime``, ``rinseTime``, ``circulateTime``, ``drainTime``,
  ``delayTime`` (limits from the ``*Bounds`` details when they carry
  ``min``/``max``; their layout is not documented)
* buttons: ``filter``, ``backwash``, ``circulate``, ``drain``, ``coverOpen``,
  ``coverClose`` (``hasCover``), ``skipDelay``, ``ackError``

* buttons "Reset" (``reset``, a pulse) and "Child lock on" / "Child lock
  off" (``disable/{1|0}``; the spec has no state for it)

Not used: ``startCycle`` with custom times (set the cycle time, then start
the cycle). The schedule is a PoolDaytimer sub-control (controls/daytimer.py).
"""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, Platform, UnitOfTime

from .base import SetupContext
from .spec import (
    BinarySpec,
    online,
    ButtonSpec,
    NumberSpec,
    SelectSpec,
    SensorSpec,
    SpecNumber,
    SpecSensor,
    SwitchSpec,
    build_spec_entities,
    integer,
    mapped,
    number,
    spec_controls,
    temperature_unit,
)

OP_MODES = {0: "Out of order", 1: "Automatic", 2: "Service mode"}
TEMP_MODES = {0: "Off", 1: "Automatic", 2: "Automatic heating", 3: "Automatic cooling", 4: "Manual heating",
              5: "Manual cooling"}
CYCLES = {0: "none", 1: "filter", 2: "flushing", 3: "circulate", 4: "drain"}
VALVE = {-1: "moving", 0: "filter", 1: "backwash", 2: "clearwash", 3: "circulate", 4: "closed", 5: "drain",
         6: "relieve"}
VALVE_SETTABLE = {k: v.capitalize() for k, v in VALVE.items() if 0 <= k <= 5}
ERRORS = {0: "none", 1: "was_present", 2: "present", 3: "offline"}


def _detail(name: str, default=False):
    return lambda control: bool((control.get("details") or {}).get(name, default))


def _machine(kind: int):
    return lambda control: integer((control.get("details") or {}).get("swimmingMachineType")) == kind


def _bound(name: str, edge: str):
    def read(control: dict) -> float | None:
        bounds = (control.get("details") or {}).get(name)
        return number(bounds.get(edge)) if isinstance(bounds, dict) else None

    return read


def _cycle_time(key: str, name: str, bounds: str) -> NumberSpec:
    return NumberSpec(key=f"{key}-time", state=f"{key}Time", name=f"{name} time", command=f"{key}Time/{{value}}",
                      min=0, max=86400, step=1, min_fn=_bound(bounds, "min"), max_fn=_bound(bounds, "max"),
                      unit=UnitOfTime.SECONDS, device_class=NumberDeviceClass.DURATION, mode=NumberMode.BOX,
                      category=EntityCategory.CONFIG)


def _custom(index: int) -> SensorSpec:
    def unit(control: dict) -> str | None:
        return (control.get("details") or {}).get(f"customUnit{index}") or None

    return SensorSpec(key=f"custom{index}", state=f"custom{index}", name=f"Custom {index}", unit_fn=unit,
                      state_class=SensorStateClass.MEASUREMENT, when=_detail(f"hasCustom{index}", True))


def _enum(key, state, name, options, **kw) -> SensorSpec:
    return SensorSpec(key=key, state=state, name=name, device_class=SensorDeviceClass.ENUM,
                      options=tuple(options.values()), value=mapped(options), **kw)


class CustomValue(SpecSensor):
    """custom1/custom2: named after ``customName*`` when set."""

    def __init__(self, control: dict, spec: SensorSpec) -> None:
        index = spec.key[-1]
        label = (control.get("details") or {}).get(f"customName{index}")
        if label:
            spec = SensorSpec(**{**spec.__dict__, "name": str(label)})
        super().__init__(control, spec)


def _temperatures(control: dict, ctx: SetupContext) -> list:
    unit = temperature_unit(ctx.loxconfig)
    sensors = build_spec_entities(control, (
        SensorSpec(key="", state="tempActual", name="", device_class=SensorDeviceClass.TEMPERATURE, unit=unit,
                   state_class=SensorStateClass.MEASUREMENT, icon="mdi:pool-thermometer"),
        SensorSpec(key="temp-target", state="tempTarget", name="Target temperature",
                   device_class=SensorDeviceClass.TEMPERATURE, unit=unit),
    ), SpecSensor)
    return sensors + build_spec_entities(control, (_custom(1), _custom(2)), CustomValue)


def _target(control: dict, ctx: SetupContext) -> list:
    unit = temperature_unit(ctx.loxconfig)
    return build_spec_entities(control, (
        NumberSpec(key="target-temp", state="tempTarget", name="Target temperature", command="targetTemp/{value}",
                   min=5, max=40, step=0.5, unit=unit, device_class=NumberDeviceClass.TEMPERATURE,
                   mode=NumberMode.BOX),
    ), SpecNumber)


CONTROLS = spec_controls(
    ("PoolController",),
    sensors=(
        SensorSpec(key="water-level", state="waterLevel", name="Water level", state_class=SensorStateClass.MEASUREMENT,
                   unit_fn=lambda c: (c.get("details") or {}).get("waterLevelUnit") or None,
                   when=_detail("hasWaterLevel", True), icon="mdi:waves-arrow-up"),
        SensorSpec(key="cover-position", state="coverPosition", name="Cover closed", unit=PERCENTAGE,
                   value=lambda v: None if number(v) is None else round(number(v) * 100),
                   when=_detail("hasCoverPosition", True), icon="mdi:pool"),
        SensorSpec(key="remaining-time", state="remainingTime", name="Cycle remaining",
                   device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.SECONDS),
        _enum("operating-mode", "currentOpMode", "Operating mode", {k: v.lower().replace(" ", "_") for k, v in OP_MODES.items()}),
        _enum("temp-mode", "currentTempMode", "Temperature mode", {k: v.lower().replace(" ", "_") for k, v in TEMP_MODES.items()}),
        _enum("cycle", "currentCycle", "Cycle", CYCLES, icon="mdi:sync"),
        _enum("valve-position", "valvePosition", "Valve position", VALVE, icon="mdi:valve"),
        _enum("error", "error", "Error", ERRORS, category=EntityCategory.DIAGNOSTIC),
    ),
    binary_sensors=(
        # error 3: the device is offline.
        online("error", (0, 1, 2)),
        BinarySpec(key="temp-cycle", state="tempModeCycleActive", name="Temperature regulation active",
                   device_class=BinarySensorDeviceClass.RUNNING),
        BinarySpec(key="pump", state="pump", name="Pump", device_class=BinarySensorDeviceClass.RUNNING,
                   icon="mdi:pump"),
        BinarySpec(key="cover-opening", state="coverOpening", name="Cover opening",
                   device_class=BinarySensorDeviceClass.MOVING, when=_detail("hasCover", True)),
        BinarySpec(key="cover-closing", state="coverClosing", name="Cover closing",
                   device_class=BinarySensorDeviceClass.MOVING, when=_detail("hasCover", True)),
        BinarySpec(key="cycle-abortable", state="cycleAbortable", name="Cycle abortable",
                   category=EntityCategory.DIAGNOSTIC),
    ),
    switches=(
        SwitchSpec(key="eco", state="ecoActive", name="Eco", on="eco/1", off="eco/0", icon="mdi:leaf"),
        SwitchSpec(key="pump", state="pump", name="Pump", on="pump/1", off="pump/0", icon="mdi:pump"),
        SwitchSpec(key="heating", state="heatingApproved", name="Heating approved", on="approveHeating/1",
                   off="approveHeating/0", when=_detail("hasHeating", True), icon="mdi:fire"),
        SwitchSpec(key="cooling", state="coolingApproved", name="Cooling approved", on="approveCooling/1",
                   off="approveCooling/0", when=_detail("hasCooling", True), icon="mdi:snowflake"),
        SwitchSpec(key="drain-valve", state="drainValve", name="Drain valve", on="drainValve/0", off="drainValve/1",
                   icon="mdi:valve-open"),
        SwitchSpec(key="swimming-machine", state="swimmingMachine", name="Swimming machine",
                   on="swimmingMachine/1", off="swimmingMachine/0", when=_machine(1), icon="mdi:swim"),
    ),
    selects=(
        SelectSpec(key="operating-mode", state="currentOpMode", name="Operating mode",
                   command="operatingMode/{value}", options=OP_MODES),
        SelectSpec(key="temp-mode", state="currentTempMode", name="Temperature mode", command="tempMode/{value}",
                   options=TEMP_MODES),
        SelectSpec(key="valve-position", state="valvePosition", name="Valve position", command="valvePos/{value}",
                   options=VALVE_SETTABLE, category=EntityCategory.CONFIG),
    ),
    numbers=(
        NumberSpec(key="swimming-machine", state="swimmingMachine", name="Swimming machine",
                   command="swimmingMachine/{value}", min=0, max=1, step=0.01, when=_machine(2), icon="mdi:swim"),
        _cycle_time("filter", "Filter", "filterBounds"),
        _cycle_time("backwash", "Backwash", "backwashBounds"),
        _cycle_time("rinse", "Rinse", "rinseBounds"),
        _cycle_time("circulate", "Circulate", "circularBounds"),
        _cycle_time("drain", "Drain", "drainBounds"),
        _cycle_time("delay", "Delay", "delayBounds"),
    ),
    buttons=(
        ButtonSpec(key="filter", command="filter", name="Start filter", icon="mdi:filter"),
        ButtonSpec(key="backwash", command="backwash", name="Start backwash", icon="mdi:backup-restore"),
        ButtonSpec(key="circulate", command="circulate", name="Start circulate", icon="mdi:sync"),
        ButtonSpec(key="drain", command="drain", name="Start drain", icon="mdi:water-pump"),
        ButtonSpec(key="cover-open", command="coverOpen", name="Open cover", when=_detail("hasCover", False)),
        ButtonSpec(key="cover-close", command="coverClose", name="Close cover", when=_detail("hasCover", False)),
        ButtonSpec(key="skip-delay", command="skipDelay", name="Skip delay", state="delayTime",
                   icon="mdi:skip-next"),
        ButtonSpec(key="ack-error", command="ackError", name="Acknowledge error", state="error",
                   icon="mdi:alert-remove"),
        ButtonSpec(key="reset", command="reset", name="Reset", icon="mdi:restart", category=EntityCategory.CONFIG),
        ButtonSpec(key="child-lock-on", command="disable/1", name="Child lock on", icon="mdi:lock",
                   category=EntityCategory.CONFIG),
        ButtonSpec(key="child-lock-off", command="disable/0", name="Child lock off", icon="mdi:lock-open",
                   category=EntityCategory.CONFIG),
    ),
    extra={Platform.SENSOR: _temperatures, Platform.NUMBER: _target},
)
