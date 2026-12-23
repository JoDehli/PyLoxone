"""Check that native heating messages reach existing HA entity attributes."""

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock, patch

from custom_components.loxone.climate import LoxoneRoomControllerV2
from custom_components.loxone.const import CLIMATE_EVENT, CONF_HVAC_AUTO_MODE
from custom_components.loxone.sensor import LoxoneClimateController


def test_hvac_native_values_are_distinct_from_the_linked_room_count():
    """A positive demand percentage and stage arrive separately from the count."""
    hass = SimpleNamespace(bus=Mock(), data={})
    controller = LoxoneClimateController(
        name="Heating and Cooling Controller",
        uuidAction="hvac",
        room="Bedroom",
        hass=hass,
        states={
            "controls": "controls-uuid",
            "demandHeat": "demand-uuid",
            "stage": "stage-uuid",
            "currentStatus": "status-uuid",
        },
    )
    assert "loxone_stage" not in controller.extra_state_attributes

    with patch.object(controller, "schedule_update_ha_state") as write_state:
        asyncio.run(
            controller.event_handler(
                SimpleNamespace(
                    data={
                        "controls-uuid": '[{"uuid": "room", "demand": 1}]',
                        "demand-uuid": 10.0,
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
        assert controller.extra_state_attributes["loxone_demand_heat_percent"] == 10.0
        assert controller.extra_state_attributes["loxone_stage"] == 1.0
        assert controller.extra_state_attributes["loxone_current_status"] == 257.0

        asyncio.run(
            controller.event_handler(
                SimpleNamespace(
                    data={
                        "demand-uuid": 0.0,
                        "stage-uuid": 0.0,
                        "status-uuid": 0.0,
                    }
                )
            )
        )
        assert write_state.call_count == 2
        assert hass.bus.async_fire.call_count == 1
        assert controller.extra_state_attributes["heat_demand"] == 1
        assert controller.extra_state_attributes["loxone_demand_heat_percent"] == 0.0
        assert controller.extra_state_attributes["loxone_stage"] == 0.0
        assert controller.extra_state_attributes["loxone_current_status"] == 0.0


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
    assert "loxone_prepare_state" not in controller.extra_state_attributes

    with patch.object(controller, "schedule_update_ha_state") as write_state:
        asyncio.run(controller.event_handler(SimpleNamespace(data={"prepare-uuid": 1.0})))
        assert controller.extra_state_attributes["loxone_prepare_state"] == 1.0
        asyncio.run(controller.event_handler(SimpleNamespace(data={"prepare-uuid": 0.0})))
        assert controller.extra_state_attributes["loxone_prepare_state"] == 0.0
        assert write_state.call_count == 2


def test_diagnostics_ignore_unrelated_events_and_missing_states():
    """Older structures should not fabricate a zero diagnostic reading."""
    controller = LoxoneClimateController(
        name="HVAC", uuidAction="source", room="Bedroom",
        hass=SimpleNamespace(bus=Mock(), data={}),
        states={"stage": "stage-uuid"},
    )
    with patch.object(controller, "schedule_update_ha_state") as write:
        asyncio.run(controller.event_handler(SimpleNamespace(data={"other": 10.0})))
        write.assert_not_called()
        assert "loxone_stage" not in controller.extra_state_attributes
        asyncio.run(controller.event_handler(SimpleNamespace(data={"stage-uuid": 0.0})))
        write.assert_called_once_with()
        attrs = controller.extra_state_attributes
        assert attrs["loxone_stage"] == 0.0
        assert "loxone_current_status" not in attrs
        assert "loxone_demand_heat_percent" not in attrs


def test_partial_updates_preserve_other_native_diagnostics():
    """Each native diagnostic is delivered independently by the Miniserver."""
    controller = LoxoneClimateController(
        name="HVAC", uuidAction="source", room="Bedroom",
        hass=SimpleNamespace(bus=Mock(), data={}),
        states={"stage": "stage", "currentStatus": "status", "demandHeat": "heat"},
    )
    with patch.object(controller, "schedule_update_ha_state"):
        for data in ({"stage": 2.0}, {"status": 257.0}, {"heat": 10.5}, {"stage": 0.0}):
            asyncio.run(controller.event_handler(SimpleNamespace(data=data)))
    attrs = controller.extra_state_attributes
    assert attrs["loxone_stage"] == 0.0
    assert attrs["loxone_current_status"] == 257.0
    assert attrs["loxone_demand_heat_percent"] == 10.5
