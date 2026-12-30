"""Check every entity the tests create against the rules of Home Assistant.

After each test this pytest plugin (loaded by the conftest.py of the
repository) looks at the PyLoxone entities the test created: a known device
class, a unit that fits it, a possible state class, options for an enum, a
valid entity category. It also collects what Home Assistant reports as
deprecated ("Detected code that ...", "will stop working"). Any finding fails
the test.
"""

from __future__ import annotations

import logging
import re

import pytest
from homeassistant.helpers.entity import Entity

CREATED: list = []
REPORTS: set[str] = set()
DEPRECATION = re.compile(r"Detected (code|that custom integration)|will stop working|is deprecated", re.I)
_orig_new = object.__new__


def _new(cls, *_args, **_kwargs):
    obj = _orig_new(cls)
    CREATED.append(obj)
    return obj


Entity.__new__ = _new


class _Collector(logging.Handler):
    def emit(self, record):
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001
            return
        if record.levelno >= logging.WARNING and record.name.startswith("homeassistant") and DEPRECATION.search(message):
            REPORTS.add(f"{record.name}: {message}"[:500])


def pytest_configure():
    logging.getLogger().addHandler(_Collector())


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup():
    CREATED.clear()
    REPORTS.clear()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call():
    result = yield
    findings = {f"{type(entity).__name__}: {problem}" for entity in CREATED for problem in check(entity)} | REPORTS
    if findings:
        pytest.fail("Home Assistant check:\n" + "\n".join(sorted(findings)), pytrace=False)
    return result


def _get(entity, name):
    try:
        return getattr(entity, name)
    except Exception:
        return "<error>"


def check(entity):
    from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
    from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
    from homeassistant.components.number import NumberEntity
    from homeassistant.components.number.const import DEVICE_CLASS_UNITS as NUMBER_UNITS, NumberDeviceClass
    from homeassistant.components.select import SelectEntity
    from homeassistant.components.sensor import (DEVICE_CLASS_STATE_CLASSES, DEVICE_CLASS_UNITS, SensorDeviceClass,
                                                 SensorEntity, SensorStateClass)
    from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
    from homeassistant.const import EntityCategory

    problems = []
    if not type(entity).__module__.startswith("custom_components.loxone"):
        return problems
    category = _get(entity, "entity_category")
    if category not in (None, "<error>") and category not in list(EntityCategory):
        problems.append(f"entity_category {category!r}")
    if isinstance(entity, SensorEntity):
        dc, unit, sc = _get(entity, "device_class"), _get(entity, "native_unit_of_measurement"), _get(entity, "state_class")
        value = _get(entity, "native_value")
        if dc not in (None, "<error>"):
            try:
                dc = SensorDeviceClass(dc)
            except ValueError:
                problems.append(f"unknown sensor device_class {dc!r}")
                dc = None
        if dc is not None and dc != "<error>":
            units = DEVICE_CLASS_UNITS.get(dc)
            if units is not None and unit not in units:
                problems.append(f"unit {unit!r} not valid for {dc} (allowed {sorted(map(str, units - {None}))[:8]})")
            classes = DEVICE_CLASS_STATE_CLASSES.get(dc)
            if sc not in (None, "<error>") and classes is not None and SensorStateClass(sc) not in classes:
                problems.append(f"state_class {sc} impossible for {dc}")
            if dc == SensorDeviceClass.ENUM and not _get(entity, "options"):
                problems.append("enum without options")
            if dc == SensorDeviceClass.ENUM and value not in (None, "<error>") and value not in (_get(entity, "options") or []):
                problems.append(f"enum value {value!r} not in options")
        if sc not in (None, "<error>") and value not in (None, "<error>") and not isinstance(value, (int, float)):
            try:
                float(value)
            except (TypeError, ValueError):
                problems.append(f"state_class {sc} with non-numeric value {value!r}")
    if isinstance(entity, NumberEntity):
        dc, unit = _get(entity, "device_class"), _get(entity, "native_unit_of_measurement")
        if dc not in (None, "<error>"):
            try:
                units = NUMBER_UNITS.get(NumberDeviceClass(dc))
                if units is not None and unit not in units:
                    problems.append(f"number unit {unit!r} not valid for {dc}")
            except ValueError:
                problems.append(f"unknown number device_class {dc!r}")
        lo, hi, step = _get(entity, "native_min_value"), _get(entity, "native_max_value"), _get(entity, "native_step")
        if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and lo > hi:
            problems.append(f"min {lo} > max {hi}")
        if isinstance(step, (int, float)) and step <= 0:
            problems.append(f"step {step}")
    for base, enum in ((BinarySensorEntity, BinarySensorDeviceClass), (ButtonEntity, ButtonDeviceClass),
                       (SwitchEntity, SwitchDeviceClass)):
        if isinstance(entity, base):
            dc = _get(entity, "device_class")
            if dc not in (None, "<error>"):
                try:
                    enum(dc)
                except ValueError:
                    problems.append(f"unknown {base.__name__} device_class {dc!r}")
    if isinstance(entity, SelectEntity):
        opts, cur = _get(entity, "options"), _get(entity, "current_option")
        if cur not in (None, "<error>") and isinstance(opts, list) and cur not in opts:
            problems.append(f"current_option {cur!r} not in options")
    return problems
