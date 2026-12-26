"""Read-only native IRCv2 diagnostics without changing climate semantics."""

import json
from datetime import datetime, UTC
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from custom_components.loxone.climate import (
    ActiveMode,
    ActiveState,
    LoxoneRoomControllerV2,
    OperatingMode,
    override_end_from_entries,
)
from custom_components.loxone.const import CONF_HVAC_AUTO_MODE


def _controller(**values):
    """Populate only states reported by a given controller."""
    controller = LoxoneRoomControllerV2(
        name="Bedroom",
        uuidAction="room",
        room="Bedroom",
        hass=SimpleNamespace(),
        states={key: f"uuid-{key}" for key in values},
        details={"timerModes": []},
        **{CONF_HVAC_AUTO_MODE: 0},
    )
    controller._state_attr_values = {f"uuid-{key}": val for key, val in values.items()}  # noqa: SLF001
    return controller


def test_native_temperature_and_codes_do_not_change_range():
    controller = _controller(
        tempTarget=21.5,
        comfortTemperature=21.0,
        comfortTemperatureCool=24.0,
        comfortTemperatureOffset=0,
        comfortTolerance=0.5,
        excessEnergyTempOffset=-0.2,
        temperatureBoundaryInfo=1.0,
        capabilities=3.0,
        openWindow=0.0,
    )
    controller.operating_mode = OperatingMode.AUTO_HEAT_COOL
    controller.active_state = ActiveState(mode=ActiveMode.COMFORT, value=0)
    controller._range_possible = True  # noqa: SLF001
    attrs = controller.extra_state_attributes
    assert attrs["effective_target_temperature"] == 21.5
    assert attrs["comfort_temperature_offset"] == 0
    assert attrs["comfort_tolerance"] == 0.5
    assert attrs["excess_energy_temp_offset"] == -0.2
    assert attrs["temperature_boundary_info"] == 1
    assert attrs["capabilities"] == 3
    assert attrs["open_window"] is False
    assert controller.native_target_temperature is None
    assert controller.native_target_temperature_low == 21.0
    assert controller.native_target_temperature_high == 24.0


@pytest.mark.parametrize("value", [None, "bad", True, float("nan"), float("inf")])
def test_bad_native_temperature_values_are_omitted(value):
    attrs = _controller(tempTarget=value, comfortTemperatureOffset=value).extra_state_attributes
    assert "effective_target_temperature" not in attrs
    assert "comfort_temperature_offset" not in attrs


def test_absent_states_are_distinct_from_zero():
    attrs = _controller().extra_state_attributes
    assert "capabilities" not in attrs
    assert "open_window" not in attrs
    assert "temperature_boundary_info" not in attrs
    assert "override_entries" not in attrs
    attrs = _controller(capabilities=0, openWindow=1, temperatureBoundaryInfo=0).extra_state_attributes
    assert attrs["capabilities"] == 0
    assert attrs["temperature_boundary_info"] == 0
    assert attrs["open_window"] is True


def test_invalid_optional_states_are_omitted():
    attrs = _controller(
        overrideReason="bad",
        active=float("inf"),
        useOutdoor=0.5,
        shadingHeatTemp=True,
        shadingOut=float("nan"),
        fan="bad",
        ventMode=None,
        airDeviceState=-1,
    ).extra_state_attributes
    assert attrs["is_overridden"] is False
    assert {
        "override_reason", "active", "use_outdoor", "shading_heat_temperature",
        "shading_output", "fan", "vent_mode", "air_device_state",
    }.isdisjoint(attrs)


def test_override_entries_preserve_context_and_timer_end():
    raw = json.dumps(
        [
            {"start": 565296777, "end": 565298575, "reason": 11, "level": -1, "isTimer": True, "source": None},
            {"start": 0, "end": 0, "reason": 13, "level": 1, "severity": 3, "isTimer": False, "source": "HVAC"},
        ]
    )
    attrs = _controller(overrideEntries=raw, overrideReason=11).extra_state_attributes
    entries = attrs["override_entries"]
    assert entries[0] == {
        "start": "2026-11-30T18:52:57+00:00",
        "end": "2026-11-30T19:22:55+00:00",
        "reason": 11,
        "level": -1,
        "is_timer": True,
        "source": None,
    }
    assert entries[1] == {
        "start": None,
        "end": None,
        "reason": 13,
        "level": 1,
        "severity": 3,
        "is_timer": False,
        "source": "HVAC",
    }
    assert datetime.fromisoformat(attrs["override_until"]) == datetime(2026, 11, 30, 19, 22, 55, tzinfo=UTC)
    assert _controller(overrideEntries="[]").extra_state_attributes["override_entries"] == []


@pytest.mark.parametrize("raw", [None, "", "bad", "{}", "[null]", '[{"end":1e300,"isTimer":true}]'])
def test_bad_override_data_never_produces_an_invalid_timer(raw):
    attrs = _controller(overrideEntries=raw).extra_state_attributes
    assert attrs["override_until"] is None
    assert override_end_from_entries(raw) is None
    if raw != '[{"end":1e300,"isTimer":true}]':
        assert "override_entries" not in attrs


async def test_partial_irc_updates_preserve_other_diagnostics():
    controller = _controller(tempTarget=22, comfortTemperatureOffset=0, capabilities=3)
    with patch.object(controller, "schedule_update_ha_state") as write:
        await controller.event_handler(SimpleNamespace(data={"uuid-tempTarget": 20.5}))
        assert write.call_count == 1
    attrs = controller.extra_state_attributes
    assert attrs["effective_target_temperature"] == 20.5
    assert attrs["comfort_temperature_offset"] == 0
    assert attrs["capabilities"] == 3


async def test_irc_diagnostics_reach_ha_state_machine(  # noqa: PLR0913
    hass, loxapp3, monkeypatch, mock_connection, mock_entry, setup_loxone_entry
):
    """Native messages reach HA without commands or a new entity."""
    from homeassistant.helpers import entity_registry as er

    room = next(c for c in loxapp3["controls"].values() if c["type"] == "IRoomControllerV2")
    values = {
        "tempTarget": 22.5,
        "comfortTemperatureOffset": 0.0,
        "comfortTolerance": 0.5,
        "excessEnergyTempOffset": -0.5,
        "temperatureBoundaryInfo": 1.0,
        "capabilities": 3.0,
        "openWindow": 1.0,
        "overrideEntries": '[{"reason":2,"start":1,"end":0,"isTimer":false}]',
        "overrideReason": 2.0,
        "shadingHeatTemp": 23.0,
        "shadingCoolTemp": 25.5,
        "shadingOut": 0.0,
        "fan": 1.0,
        "ventMode": 2.0,
        "airDeviceState": 255.0,
        "useOutdoor": 0.0,
        "active": 1.0,
    }
    states = {
        name: f"63746c3a-0121-9696-ffff-0000000000{i:02d}{i:04d}"
        for i, name in enumerate(values, 10)
    }
    for name, uuid in states.items():
        monkeypatch.setitem(room["states"], name, uuid)
    entry = await setup_loxone_entry(mock_entry)
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("climate", "loxone", room["uuidAction"])
    assert entity_id
    sent = list(mock_connection.sent)
    for name, value in values.items():
        mock_connection.feed(states[name], value)
    await hass.async_block_till_done()
    attrs = hass.states.get(entity_id).attributes
    assert attrs["effective_target_temperature"] == 22.5
    assert attrs["comfort_temperature_offset"] == 0
    assert attrs["comfort_tolerance"] == 0.5
    assert attrs["excess_energy_temp_offset"] == -0.5
    assert attrs["temperature_boundary_info"] == 1
    assert attrs["capabilities"] == 3
    assert attrs["open_window"] is True
    assert attrs["override_reason"] == 2
    assert attrs["is_overridden"] is True
    assert attrs["shading_heat_temperature"] == 23
    assert attrs["shading_cool_temperature"] == 25.5
    assert attrs["shading_output"] == 0
    assert attrs["fan"] == 1
    assert attrs["vent_mode"] == 2
    assert attrs["air_device_state"] == 255
    assert attrs["use_outdoor"] == 0
    assert attrs["active"] == 1
    assert attrs["override_entries"] == [
        {"reason": 2, "start": "2009-01-01T00:00:01+00:00", "end": None, "is_timer": False}
    ]
    assert mock_connection.sent == sent
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
