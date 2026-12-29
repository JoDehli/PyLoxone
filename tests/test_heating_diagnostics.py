"""Check that native heating messages reach existing HA entity attributes."""

import asyncio
import json

import pytest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from custom_components.loxone.climate import LoxoneRoomControllerV2
from custom_components.loxone.const import CLIMATE_EVENT, CONF_HVAC_AUTO_MODE
from custom_components.loxone.sensor import LoxoneClimateController


def test_hvac_diagnostics_preserve_linked_room_counts():
    """Stage and status arrive independently of the linked-room count."""
    hass = SimpleNamespace(bus=Mock(), data={})
    controller = LoxoneClimateController(
        name="Heating and Cooling Controller",
        uuidAction="hvac",
        room="Bedroom",
        hass=hass,
        states={
            "controls": "controls-uuid",
            "stage": "stage-uuid",
            "currentStatus": "status-uuid",
        },
    )
    assert "stage" not in controller.extra_state_attributes

    with patch.object(controller, "schedule_update_ha_state") as write_state:
        asyncio.run(
            controller.event_handler(
                SimpleNamespace(
                    data={
                        "controls-uuid": '[{"uuid": "room", "demand": 1}]',
                        "stage-uuid": 1.0,
                        "status-uuid": 257.0,
                    }
                )
            )
        )
        write_state.assert_called_once_with()
        hass.bus.async_fire.assert_called_once_with(CLIMATE_EVENT, {"uuid": "room", "value": 1})
        assert controller.native_value == "Heating (1)"
        assert controller.extra_state_attributes["heat_demand"] == 1
        assert controller.extra_state_attributes["stage"] == 1.0
        assert controller.extra_state_attributes["current_status"] == 257.0
        assert controller.extra_state_attributes["current_status_flags"] == [
            "heating_stage_1",
            "fan_overrun_delay",
        ]

        asyncio.run(
            controller.event_handler(
                SimpleNamespace(
                    data={
                        "stage-uuid": 0.0,
                        "status-uuid": 0.0,
                    }
                )
            )
        )
        assert write_state.call_count == 2
        assert hass.bus.async_fire.call_count == 1
        assert controller.extra_state_attributes["heat_demand"] == 1
        assert controller.extra_state_attributes["stage"] == 0.0
        assert controller.extra_state_attributes["current_status"] == 0.0
        assert controller.extra_state_attributes["current_status_flags"] == []


def test_room_preparation_is_exported_even_when_idle():
    """The room preparation code can be distinguished from unknown and idle."""
    controller = LoxoneRoomControllerV2(
        name="Bedroom",
        uuidAction="room",
        room="Bedroom",
        hass=SimpleNamespace(),
        states={"prepareState": "prepare-uuid"},
        details={"timerModes": []},
        **{CONF_HVAC_AUTO_MODE: 0},
    )
    assert "prepare_state" not in controller.extra_state_attributes

    with patch.object(controller, "schedule_update_ha_state") as write_state:
        asyncio.run(controller.event_handler(SimpleNamespace(data={"prepare-uuid": -1.0})))
        assert controller.extra_state_attributes["prepare_state"] == -1
        asyncio.run(controller.event_handler(SimpleNamespace(data={"prepare-uuid": 0.0})))
        assert controller.extra_state_attributes["prepare_state"] == 0.0
        assert write_state.call_count == 2


def test_diagnostics_ignore_unrelated_events_and_missing_states():
    """Older structures should not fabricate a zero diagnostic reading."""
    controller = LoxoneClimateController(
        name="HVAC",
        uuidAction="source",
        room="Bedroom",
        hass=SimpleNamespace(bus=Mock(), data={}),
        states={"stage": "stage-uuid"},
    )
    with patch.object(controller, "schedule_update_ha_state") as write:
        asyncio.run(controller.event_handler(SimpleNamespace(data={"other": 10.0})))
        write.assert_not_called()
        assert "stage" not in controller.extra_state_attributes
        asyncio.run(controller.event_handler(SimpleNamespace(data={"stage-uuid": 0.0})))
        write.assert_called_once_with()
        attrs = controller.extra_state_attributes
        assert attrs["stage"] == 0.0
        assert "current_status" not in attrs
        assert "current_status_flags" not in attrs


def test_partial_updates_preserve_other_native_diagnostics():
    """Each native diagnostic is delivered independently by the Miniserver."""
    controller = LoxoneClimateController(
        name="HVAC",
        uuidAction="source",
        room="Bedroom",
        hass=SimpleNamespace(bus=Mock(), data={}),
        states={"stage": "stage", "currentStatus": "status"},
    )
    with patch.object(controller, "schedule_update_ha_state"):
        for data in ({"stage": 2.0}, {"status": 257.0}, {"stage": 0.0}):
            asyncio.run(controller.event_handler(SimpleNamespace(data=data)))
    attrs = controller.extra_state_attributes
    assert attrs["stage"] == 0.0
    assert attrs["current_status"] == 257.0


def test_invalid_diagnostics_do_not_reset_linked_room_demand():
    """Only a message for the controls UUID can update the room counts."""
    hass = SimpleNamespace(bus=Mock(), data={})
    controller = LoxoneClimateController(
        name="HVAC",
        uuidAction="source",
        room="Bedroom",
        hass=hass,
        states={"controls": "linked", "stage": "stage", "currentStatus": "status"},
    )
    with patch.object(controller, "schedule_update_ha_state"):
        asyncio.run(
            controller.event_handler(
                SimpleNamespace(
                    data={
                        "linked": '[{"uuid": "room", "demand": 1}]',
                        "stage": "[]",
                        "status": float("nan"),
                    }
                )
            )
        )
    attrs = controller.extra_state_attributes
    assert attrs["heat_demand"] == 1
    assert "stage" not in attrs
    assert "current_status" not in attrs
    hass.bus.async_fire.assert_called_once_with(CLIMATE_EVENT, {"uuid": "room", "value": 1})


@pytest.mark.parametrize("controller_type", ["ClimateController", "ClimateControllerUS"])
async def test_heating_diagnostics_reach_ha_state_machine(  # noqa: PLR0913
    hass, loxapp3, monkeypatch, mock_connection, mock_entry, setup_loxone_entry, controller_type
):
    """Use the upstream offline HA harness, mocking only the connection."""
    from homeassistant.helpers import entity_registry as er

    controls = loxapp3["controls"]
    source = next(c for c in controls.values() if c["type"] == controller_type)
    room = next(c for c in controls.values() if c["type"] == "IRoomControllerV2")
    test_states = {
        "controls": "63746c3a-0121-9696-ffff-0000000000010001",
        "stage": "63746c3a-0121-9696-ffff-0000000000030003",
        "currentStatus": "63746c3a-0121-9696-ffff-0000000000040004",
    }
    for key, uuid in test_states.items():
        monkeypatch.setitem(source["states"], key, uuid)
    entry = await setup_loxone_entry(mock_entry)
    registry = er.async_get(hass)
    source_id = registry.async_get_entity_id("sensor", "loxone", source["uuidAction"])
    room_id = registry.async_get_entity_id("climate", "loxone", room["uuidAction"])
    assert source_id
    assert room_id
    assert "stage" not in hass.states.get(source_id).attributes
    sent = list(mock_connection.sent)

    mock_connection.feed(test_states["controls"], json.dumps([{"uuid": room["uuidAction"], "demand": 1}]))
    mock_connection.feed(test_states["stage"], 1.0)
    mock_connection.feed(test_states["currentStatus"], 257.0)
    mock_connection.feed(room["states"]["prepareState"], 0.0)
    await hass.async_block_till_done()
    state = hass.states.get(source_id)
    assert state.state == "Heating (1)"
    assert state.attributes["heat_demand"] == 1
    assert state.attributes["stage"] == 1.0
    assert state.attributes["current_status"] == 257.0
    assert state.attributes["current_status_flags"] == ["heating_stage_1", "fan_overrun_delay"]
    assert hass.states.get(room_id).attributes["prepare_state"] == 0.0

    mock_connection.feed(test_states["stage"], 0.0)
    mock_connection.feed(room["states"]["prepareState"], 1.0)
    await hass.async_block_till_done()
    state = hass.states.get(source_id)
    assert state.attributes["stage"] == 0.0
    assert state.attributes["current_status"] == 257.0
    assert state.attributes["current_status_flags"] == ["heating_stage_1", "fan_overrun_delay"]
    assert state.attributes["heat_demand"] == 1
    assert hass.states.get(room_id).attributes["prepare_state"] == 1.0
    assert mock_connection.sent == sent
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.parametrize("controller_type", ["ClimateController", "ClimateControllerUS"])
async def test_hvac_percentage_sensors_are_opt_in(  # noqa: PLR0913
    hass, loxapp3, monkeypatch, mock_connection, mock_entry, setup_loxone_entry, controller_type
):
    """Enable registered diagnostics and exercise live-style value messages."""
    from homeassistant.helpers import entity_registry as er

    controls = loxapp3["controls"].values()
    hvac = next(control for control in controls if control["type"] == controller_type)
    without_states = next(
        control for control in controls
        if control["type"] in ("ClimateController", "ClimateControllerUS")
        and control["type"] != controller_type
    )
    sources = (
        ("demandHeat", "heat-demand-percent", "heat", 37.5, "measurement"),
        ("demandCool", "cool-demand-percent", "cool", 0, "measurement"),
        ("threshold", "demand-threshold-percent", "threshold", 100, None),
    )
    for state, _, uuid, _, _ in sources:
        monkeypatch.setitem(hvac["states"], state, uuid)

    entry = await setup_loxone_entry(mock_entry)
    registry = er.async_get(hass)
    other_uuid = without_states["uuidAction"]
    other_id = registry.async_get_entity_id("sensor", "loxone", other_uuid)
    assert other_id is not None
    other_summary = hass.states.get(other_id)
    assert other_summary is not None
    assert "stage" not in other_summary.attributes
    assert "current_status" not in other_summary.attributes
    assert "current_status_flags" not in other_summary.attributes

    parent_uuid = hvac["uuidAction"]
    parent_id = registry.async_get_entity_id("sensor", "loxone", parent_uuid)
    registered = []
    for _, key, uuid, value, state_class in sources:
        assert registry.async_get_entity_id("sensor", "loxone", f"{other_uuid}-{key}") is None
        entity_id = registry.async_get_entity_id("sensor", "loxone", f"{parent_uuid}-{key}")
        entity = registry.async_get(entity_id)
        assert entity.device_id == registry.async_get(parent_id).device_id
        assert entity.entity_category == "diagnostic"
        assert entity.disabled_by == er.RegistryEntryDisabler.INTEGRATION
        assert hass.states.get(entity_id) is None
        registered.append((entity_id, uuid, value, state_class))
        registry.async_update_entity(entity_id, disabled_by=None)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    sent = list(mock_connection.sent)
    for entity_id, uuid, value, _ in registered:
        assert hass.states.get(entity_id).state == "unknown"
        mock_connection.feed(uuid, value)
    await hass.async_block_till_done()

    for entity_id, _, value, state_class in registered:
        state = hass.states.get(entity_id)
        assert float(state.state) == value
        assert state.attributes["unit_of_measurement"] == "%"
        assert state.attributes.get("state_class") == state_class
    for invalid in (True, "50", float("nan"), float("inf"), -1, 101):
        mock_connection.feed("heat", invalid)
    await hass.async_block_till_done()
    assert hass.states.get(registered[0][0]).state == "37.5"
    assert mock_connection.sent == sent
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("code", "flags"),
    [
        (1, ["heating_stage_1"]),
        (2, ["heating_stage_2"]),
        (4, ["emergency_heating"]),
        (8, ["cooling_stage_1"]),
        (16, ["cooling_stage_2"]),
        (32, ["switching_to_cooling"]),
        (64, ["switching_to_heating"]),
        (128, ["reversing_valve_delay"]),
        (256, ["fan_overrun_delay"]),
        (512, ["minimum_off_time_delay"]),
        (1024, ["heating_outdoor_temperature_limit"]),
        (2048, ["cooling_outdoor_temperature_limit"]),
        (4096, ["insufficient_cooling_demand"]),
        (8192, ["insufficient_heating_demand"]),
        (513, ["heating_stage_1", "minimum_off_time_delay"]),
        (16385, ["heating_stage_1"]),  # Unknown bit retained in raw status.
        (0, []),
    ],
)
def test_hvac_decodes_documented_status_bits(code, flags):
    """Known flags are stable and unknown bits don't fabricate diagnostics."""
    controller = LoxoneClimateController(
        name="HVAC",
        uuidAction="source",
        room="Bedroom",
        hass=SimpleNamespace(bus=Mock(), data={}),
        states={"currentStatus": "status"},
    )
    with patch.object(controller, "schedule_update_ha_state"):
        asyncio.run(controller.event_handler(SimpleNamespace(data={"status": float(code)})))
    assert controller.extra_state_attributes["current_status"] == code
    assert controller.extra_state_attributes["current_status_flags"] == flags


@pytest.mark.parametrize("value", [-1, 0.5, True, None, float("nan")])
def test_hvac_does_not_decode_invalid_status(value):
    """Invalid or negative bitmasks must not appear as a list of active flags."""
    controller = LoxoneClimateController(
        name="HVAC",
        uuidAction="source",
        room="Bedroom",
        hass=SimpleNamespace(bus=Mock(), data={}),
        states={"currentStatus": "status"},
    )
    with patch.object(controller, "schedule_update_ha_state"):
        asyncio.run(controller.event_handler(SimpleNamespace(data={"status": value})))
    assert "current_status_flags" not in controller.extra_state_attributes
