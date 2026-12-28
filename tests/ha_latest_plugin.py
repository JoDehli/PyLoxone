"""pytest plugin for a run against the newest Home Assistant (scripts/test-ha-latest).

``pytest-homeassistant-custom-component`` pins an older Home Assistant, so
the newest one runs without it (and without tests/conftest.py, which needs
it). This plugin

* leaves out the test files that import the harness, and skips the tests
  that need one of its fixtures (``hass`` and friends);
* records every entity the other tests create and checks it against the
  rules of the installed Home Assistant: a known device class, a unit that
  fits it, a possible state class, options for an enum, a valid entity
  category;
* collects what Home Assistant reports as deprecated ("Detected code that
  ...", "will stop working").

Any entity problem or deprecation report fails the run. A summary is
printed at the end and written to ``.ha-latest-report.json``.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import pytest
from homeassistant.helpers.entity import Entity

REPORT = Path(".ha-latest-report.json")
CREATED: list = []
REPORTS: set[str] = set()
_orig_new = object.__new__


def _new(cls, *args, **kwargs):
    obj = _orig_new(cls)
    CREATED.append(obj)
    return obj


Entity.__new__ = _new

DEPRECATION = re.compile(r"Detected (code|that custom integration)|will stop working|is deprecated", re.I)


class _Collector(logging.Handler):
    def emit(self, record):
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001
            return
        if record.levelno >= logging.WARNING and record.name.startswith("homeassistant") and DEPRECATION.search(message):
            REPORTS.add(f"{record.name}: {message}"[:500])


def pytest_configure(config):
    logging.getLogger().addHandler(_Collector())


def pytest_ignore_collect(collection_path, config):
    if collection_path.suffix == ".py" and collection_path.name.startswith("test_"):
        return "pytest_homeassistant_custom_component" in collection_path.read_text()
    return None


def pytest_collection_modifyitems(config, items):
    for item in items:
        info = getattr(item, "_fixtureinfo", None)
        if info is None:
            continue
        missing = [name for name in info.names_closure if name not in info.name2fixturedefs and name != "request"]
        if missing:
            item.add_marker(pytest.mark.skip(reason=f"needs the Home Assistant test harness ({missing[0]})"))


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



def pytest_sessionfinish(session, exitstatus):
    import homeassistant.const

    found: dict = {}
    for entity in CREATED:
        try:
            problems = check(entity)
        except Exception as err:  # noqa: BLE001
            problems = [f"check error {err!r}"]
        for problem in problems:
            key = (f"{type(entity).__module__}.{type(entity).__name__}", problem)
            found.setdefault(key, set()).add(str(_get(entity, "_attr_name")))
    report = {
        "homeassistant": homeassistant.const.__version__,
        "entities_checked": len(CREATED),
        "problems": [{"class": k[0], "problem": k[1], "examples": sorted(v)[:5]} for k, v in sorted(found.items())],
        "deprecations": sorted(REPORTS),
    }
    REPORT.write_text(json.dumps(report, indent=1, default=str))
    lines = [f"Home Assistant {report['homeassistant']}: {report['entities_checked']} entities checked, "
             f"{len(report['problems'])} problems, {len(report['deprecations'])} deprecation reports"]
    lines += [f"  PROBLEM {p['class']}: {p['problem']} (e.g. {', '.join(p['examples'][:2])})" for p in report["problems"]]
    lines += [f"  DEPRECATED {d}" for d in report["deprecations"]]
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        reporter.write_line("")
    for line in lines:
        if reporter is not None:
            reporter.write_line(line)
        else:
            print(line)
    if (report["problems"] or report["deprecations"]) and session.exitstatus == 0:
        session.exitstatus = 1
