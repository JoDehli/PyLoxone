"""ClimateController demand events: fire only on change."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.loxone.const import CLIMATE_EVENT
from custom_components.loxone.sensor import LoxoneClimateController

CONTROLS_UUID = "controls-state-uuid"


def _controller():
    ctrl = LoxoneClimateController.__new__(LoxoneClimateController)
    ctrl.hass = MagicMock()
    ctrl._stateAttribUuids = {"controls": CONTROLS_UUID}
    ctrl._stateAttribValues = {}
    ctrl._heat_demand = 0
    ctrl._cool_demand = 0
    ctrl._last_demand = {}
    ctrl.schedule_update_ha_state = MagicMock()
    return ctrl


def _event(rooms):
    e = MagicMock()
    e.data = {CONTROLS_UUID: json.dumps([{"uuid": u, "demand": d} for u, d in rooms.items()])}
    return e


def _fired(ctrl):
    return [c.args for c in ctrl.hass.bus.async_fire.call_args_list]


async def test_first_list_fires_every_room():
    ctrl = _controller()
    await ctrl.event_handler(_event({"a": 1, "b": 0, "c": -1}))
    assert _fired(ctrl) == [
        (CLIMATE_EVENT, {"uuid": "a", "value": 1}),
        (CLIMATE_EVENT, {"uuid": "b", "value": 0}),
        (CLIMATE_EVENT, {"uuid": "c", "value": -1}),
    ]
    assert ctrl._heat_demand == 1
    assert ctrl._cool_demand == 1


async def test_unchanged_list_fires_nothing():
    ctrl = _controller()
    await ctrl.event_handler(_event({"a": 1, "b": 0}))
    ctrl.hass.bus.async_fire.reset_mock()
    await ctrl.event_handler(_event({"a": 1, "b": 0}))
    assert _fired(ctrl) == []
    assert ctrl._heat_demand == 1
    assert ctrl.schedule_update_ha_state.call_count == 2


async def test_only_changed_rooms_fire():
    ctrl = _controller()
    await ctrl.event_handler(_event({"a": 1, "b": 0, "c": 0}))
    ctrl.hass.bus.async_fire.reset_mock()
    await ctrl.event_handler(_event({"a": 0, "b": 0, "c": -1}))
    assert _fired(ctrl) == [
        (CLIMATE_EVENT, {"uuid": "a", "value": 0}),
        (CLIMATE_EVENT, {"uuid": "c", "value": -1}),
    ]


def test_room_controller_writes_state_only_on_change():
    from custom_components.loxone.climate import LoxoneRoomControllerV2

    rc = LoxoneRoomControllerV2.__new__(LoxoneRoomControllerV2)
    rc.uuidAction = "a"
    rc._demand = 0
    rc.schedule_update_ha_state = MagicMock()
    ev = MagicMock()
    ev.data = {"uuid": "a", "value": 1}
    rc.climate_handler(ev)
    rc.climate_handler(ev)
    ev.data = {"uuid": "other", "value": -1}
    rc.climate_handler(ev)
    assert rc._demand == 1
    assert rc.schedule_update_ha_state.call_count == 1


async def test_room_controller_added_late_picks_up_known_demand():
    from custom_components.loxone import LoxoneEntity
    from custom_components.loxone.climate import LoxoneRoomControllerV2
    from custom_components.loxone.const import CLIMATE_DEMAND_KEY

    rc = LoxoneRoomControllerV2.__new__(LoxoneRoomControllerV2)
    rc.hass = MagicMock()
    rc.hass.data = {CLIMATE_DEMAND_KEY: {"a": 1}}
    rc.uuidAction = "a"
    rc._demand = 0
    rc.async_on_remove = MagicMock()
    with patch.object(LoxoneEntity, "async_added_to_hass", new=AsyncMock()):
        await rc.async_added_to_hass()
    assert rc._demand == 1


async def test_room_controller_added_without_known_demand_keeps_default():
    from custom_components.loxone import LoxoneEntity
    from custom_components.loxone.climate import LoxoneRoomControllerV2

    rc = LoxoneRoomControllerV2.__new__(LoxoneRoomControllerV2)
    rc.hass = MagicMock()
    rc.hass.data = {}
    rc.uuidAction = "a"
    rc._demand = 0
    rc.async_on_remove = MagicMock()
    with patch.object(LoxoneEntity, "async_added_to_hass", new=AsyncMock()):
        await rc.async_added_to_hass()
    assert rc._demand == 0
