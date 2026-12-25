"""Status monitor (StatusMonitor), structure file 17.3 "StatusMonitor".

Details: ``inputs`` (monitored inputs: ``name``, ``room``, ``installPlace``,
``uuid``) and ``status`` (object of statuses: ``name``, ``prio``, ``id``
(output index, 0-9; 10 = undefined), ``color``, ``uuid``). States:
``numState0`` ... ``numState9``, ``numDef`` (number of inputs per status),
``inputStates`` (comma separated status id per input, in the order of
``inputs``; 255 = unconfigured integrated monitor).

One sensor per configured status with the number of inputs in it, named
after the status, and an inputs sensor (number of inputs) whose ``inputs``
attribute gives the status of every input. No commands.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorStateClass
from homeassistant.const import Platform

from .base import SetupContext
from .spec import SensorSpec, SpecSensor, build_spec_entities, integer, spec_controls


def statuses(control: dict) -> dict[int, str]:
    raw = (control.get("details") or {}).get("status") or {}
    entries = raw.values() if isinstance(raw, dict) else raw
    result = {}
    for status in entries:
        status_id = integer(status.get("id")) if isinstance(status, dict) else None
        if status_id is not None:
            result[status_id] = str(status.get("name") or f"Status {status_id}")
    return result


def _input_states(control: dict):
    inputs = [i for i in (control.get("details") or {}).get("inputs") or [] if isinstance(i, dict)]
    names = statuses(control)

    def attributes(value: Any, _control: dict) -> dict:
        ids = [integer(part) for part in str(value).split(",")] if value not in (None, "") else []
        result = []
        for index, entry in enumerate(inputs):
            status_id = ids[index] if index < len(ids) else None
            result.append({
                "name": entry.get("name"),
                "room": entry.get("room"),
                "place": entry.get("installPlace"),
                "status": names.get(status_id, "undefined" if status_id == 10 else None),
            })
        return {"inputs": result}

    return attributes


def _sensors(control: dict, ctx: SetupContext) -> list:
    specs = []
    for status_id, name in statuses(control).items():
        state = "numDef" if status_id == 10 else f"numState{status_id}"
        specs.append(SensorSpec(key=f"status-{status_id}", state=state, name=name, value=integer,
                                state_class=SensorStateClass.MEASUREMENT, icon="mdi:list-status"))
    specs.append(SensorSpec(key="", state="inputStates", name="",
                            value=lambda v: len(str(v).split(",")) if v not in (None, "") else 0,
                            attributes=_input_states(control), icon="mdi:monitor-eye"))
    return build_spec_entities(control, specs, SpecSensor)


CONTROLS = spec_controls(("StatusMonitor",), extra={Platform.SENSOR: _sensors})
