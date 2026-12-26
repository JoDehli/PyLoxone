"""One test per control type that had no test of its own: every type is
built from its control in the test structure (tests/fixtures), and every
state of it is pushed once.

The commands each type sends are checked in test_controls_commands.py.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from homeassistant.const import Platform

from custom_components.loxone import controls
from custom_components.loxone.controls import INDEX, SetupContext, build_control_entities

TESTS = Path(__file__).parent
STRUCTURE = json.loads((TESTS / "fixtures" / "LoxAPP3_harness.json").read_text())

# type -> {platform: entity class names}
EXPECTED = {
    "AcControl": {"climate": {"LoxoneAcControl"}},
    "AudioZoneV2": {"media_player": {"LoxoneAudioZoneV2"}},
    "ClimateController": {"sensor": None},
    "ClimateControllerUS": {"sensor": None},
    "EIBDimmer": {"light": None},
    "Gate": {"cover": {"LoxoneGate"}},
    "IRoomController": {"climate": {"LoxoneRoomController"}},
    "IRoomControllerV2": {"climate": None},
    "InfoOnlyText": {"sensor": {"LoxoneTextSensor"}},
    "Intercom": {"switch": {"LoxoneIntercomSubControl"}},
    "PresenceDetector": {"binary_sensor": {"LoxoneDigitalSensor"}},
    "Slider": {"number": {"LoxoneNumber"}},
    "SmokeAlarm": {"binary_sensor": {"LoxoneDigitalSensor", "SpecBinarySensor"}},
    "TimedSwitch": {"switch": {"LoxoneTimedSwitch"}},
    "ValueSelector": {"number": {"LoxoneNumber"}},
    "Ventilation": {"fan": {"LoxoneVentilation"}, "binary_sensor": None, "sensor": None},
}


def _controls_of(control_type: str) -> dict:
    return {key: c for key, c in STRUCTURE["controls"].items() if c.get("type") == control_type}


def _context(hass, control_type: str) -> SetupContext:
    return SetupContext(
        hass=hass,
        config_entry=SimpleNamespace(options={}, data={}, entry_id="entry"),
        miniserver=SimpleNamespace(temp_unit=0, serial="12345678"),
        loxconfig={**STRUCTURE, "controls": _controls_of(control_type)},
        async_add_entities=lambda *args, **kwargs: None,
    )


def _all_state_uuids(control: dict) -> list[str]:
    uuids = [u for u in (control.get("states") or {}).values() if isinstance(u, str)]
    for sub in (control.get("subControls") or {}).values():
        uuids += _all_state_uuids(sub)
    return uuids


@pytest.mark.parametrize("control_type", sorted(EXPECTED))
async def test_type_is_built_from_the_structure_and_follows_its_states(hass, control_type):
    found = _controls_of(control_type)
    assert found, f"{control_type} is missing from the test structure"
    for platform, classes in EXPECTED[control_type].items():
        platform = Platform(platform)
        assert (platform, control_type) in INDEX
        entities = build_control_entities(platform, _context(hass, control_type))
        assert entities, f"{control_type} built nothing on {platform}"
        if classes is not None:
            assert {type(e).__name__ for e in entities} <= classes
        values = {u: 1 for control in found.values() for u in _all_state_uuids(control)}
        for entity in entities:
            entity.hass = hass
            entity.async_write_ha_state = lambda: None
            entity.async_schedule_update_ha_state = lambda *a, **k: None
            entity.schedule_update_ha_state = lambda *a, **k: None
            handler = getattr(entity, "event_handler", None)
            if handler is not None:
                await handler(SimpleNamespace(data=values))


def test_every_registered_type_has_a_test():
    """A registered control type must be named in at least one test."""
    sources = "\n".join(p.read_text() for p in TESTS.glob("test_*.py"))
    untested = sorted(
        control_type
        for _, control_type in INDEX
        if not re.search(r"[\"']" + re.escape(control_type) + r"[\"']", sources)
    )
    assert untested == [], f"control types without a test: {untested} ({len(controls.MODULES)} modules)"
