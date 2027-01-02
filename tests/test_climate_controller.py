"""Heating and Cooling Controller / HVAC Controller: attributes and actions.

Details and values are those of a Miniserver 17.3.12.11 with both blocks.
"""

import json
from datetime import datetime, timedelta, timezone

import pytest
import voluptuous as vol
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.loxone import climate_controller
from custom_components.loxone.const import EVENT, SENDDOMAIN

HVAC = 510
HEATING_COOLING = 487
STATES = (
    "mode", "controls", "serviceMode", "fanTimerUntil", "modeTimerUntil", "emergencyTimerUntil",
    "minimumTempCooling", "maximumTempHeating", "actualOutdoorTemp", "fan", "emergencyOverride",
    "protectionTemp", "outdoorTempMode", "demandHeat", "demandCool", "threshold",
)


@pytest.fixture
def controller(hass, loxapp3, monkeypatch, mock_connection, mock_entry, setup_loxone_entry):
    """Set the entry up with one real-shaped controller; returns a small driver."""

    async def _setup(ctype=HVAC, type_="ClimateControllerUS", states=STATES, **details):
        control = next(c for c in loxapp3["controls"].values() if c["type"] == type_)
        # The structure is shared by all tests, so every change is undone.
        monkeypatch.setitem(control, "states", {state: f"hvac-{state}" for state in states})
        details = {
            "type": 0, "ctype": ctype, "capabilities": 51,
            "connectedInputs": 0, "connectedParameters": 0, "connectedOutputs": 0, **details,
        }
        if ctype is None:
            del details["ctype"]
        monkeypatch.setitem(control, "details", details)
        await setup_loxone_entry(mock_entry)
        entity_id = er.async_get(hass).async_get_entity_id("sensor", "loxone", control["uuidAction"])

        class Driver:
            uuid = control["uuidAction"]
            id = entity_id
            reply_code = 200

            async def feed(self, **values):
                for state, value in values.items():
                    mock_connection.feed(f"hvac-{state}", value)
                await hass.async_block_till_done()
                return hass.states.get(entity_id).attributes

            async def call(self, action, target=entity_id, **data):
                before = len(mock_connection.sent)
                try:
                    await hass.services.async_call(
                        "loxone", action, {"entity_id": target, **data}, blocking=True
                    )
                finally:
                    await hass.async_block_till_done()
                    self.sent = [(c["uuid"], c["value"]) for c in mock_connection.sent[before:]]
                return self.sent

        driver = Driver()

        @callback
        def _reply(event):
            if driver.reply_code is not None:
                command = f"{event.data['uuid']}/{event.data['value']}"
                hass.bus.async_fire(
                    EVENT,
                    {"control": f"nextSalt/a/b/jdev/sps/io/{command}", "Code": driver.reply_code},
                )

        hass.bus.async_listen(SENDDOMAIN, _reply)
        return driver

    return _setup


@pytest.mark.parametrize(
    ("ctype", "type_"),
    [(HVAC, "ClimateControllerUS"), (HEATING_COOLING, "ClimateControllerUS"), (None, "ClimateController")],
)
async def test_mode_numbers(controller, ctype, type_):
    """As recorded in the Loxone web interface, the same for both blocks."""
    ctrl = await controller(ctype, type_)
    numbers = {"off": 0, "auto": 1, "heating": 2, "cooling": 3}
    for name, number in numbers.items():
        attrs = await ctrl.feed(mode=float(number))
        assert (attrs["operating_mode"], attrs["mode"]) == (name, number)
        assert await ctrl.call("set_climate_controller_mode", mode=name) == [
            (ctrl.uuid, f"setMode/{number}")
        ]


async def test_start_mode_timer(controller):
    ctrl = await controller()
    until = datetime(2100, 1, 1, 14, tzinfo=timezone(timedelta(hours=1)))
    seconds = int((until - datetime(2009, 1, 1, tzinfo=timezone.utc)).total_seconds())
    assert await ctrl.call(
        "start_climate_controller_mode_timer", mode="off", until=until.isoformat(), mode_after="auto"
    ) == [(ctrl.uuid, f"startmodetimer/0/{seconds}/1")]
    # The end that was sent is the one the attribute shows.
    attrs = await ctrl.feed(modeTimerUntil=float(seconds))
    assert datetime.fromisoformat(attrs["mode_timer_until"]) == until


@pytest.mark.parametrize(("mode_after", "number"), [("auto", 1), ("heating", 2), ("off", 0)])
async def test_stop_mode_timer(controller, mode_after, number):
    """The Miniserver ignores the modes of the stop command, so the mode is set after it."""
    ctrl = await controller()
    assert await ctrl.call("stop_climate_controller_mode_timer", mode_after=mode_after) == [
        (ctrl.uuid, f"startmodetimer/{number}/0/{number}"),
        (ctrl.uuid, f"setMode/{number}"),
    ]


@pytest.mark.parametrize(
    ("action", "data"),
    [
        ("start_climate_controller_mode_timer", {"mode": "off", "until": "2100-01-01 00:00:00"}),
        ("start_climate_controller_mode_timer", {"mode": "off", "mode_after": "auto"}),
        ("start_climate_controller_mode_timer",
         {"mode": "off", "until": "2020-01-01 00:00:00", "mode_after": "auto"}),
        ("start_climate_controller_mode_timer", {"mode": "off", "until": -1, "mode_after": "auto"}),
        ("stop_climate_controller_mode_timer", {}),
    ],
)
async def test_invalid_mode_timer(controller, action, data):
    """The mode afterwards is always needed, and the end must be in the future."""
    ctrl = await controller()
    with pytest.raises(vol.Invalid):
        await ctrl.call(action, **data)
    assert ctrl.sent == []


async def test_mode_never_set_has_no_name(controller):
    """The Heating and Cooling Controller reports -1 until a mode is set."""
    attrs = await (await controller(HEATING_COOLING)).feed(mode=-1.0)
    assert attrs["mode"] == -1
    assert attrs["operating_mode"] is None


async def test_attributes(controller, loxapp3):
    room = next(c for c in loxapp3["controls"].values() if c["type"] == "IRoomControllerV2")
    ctrl = await controller()
    attrs = await ctrl.feed(
        controls=json.dumps([{"uuid": room["uuidAction"], "demand": 1}, {"uuid": "gone", "demand": 0}]),
        minimumTempCooling=15.0, maximumTempHeating=18.0, protectionTemp=12.0,
        actualOutdoorTemp=6.39, outdoorTempMode=2.0, serviceMode=1.0, fan=1.0,
        demandHeat=47.0, demandCool=0.0, threshold=28.0,
        emergencyOverride=0.0, modeTimerUntil=86400.0, fanTimerUntil=-1.0, emergencyTimerUntil=0.0,
    )
    expected = {
        "room_controllers": [
            {"uuid": room["uuidAction"], "name": room["name"], "demand": 1},
            {"uuid": "gone", "name": None, "demand": 0},
        ],
        "heat_demand": 1,
        "heat_demand_percent": 47.0,
        "cool_demand_percent": 0.0,
        "threshold": 28.0,
        "minimum_outdoor_temperature_cooling": 15.0,
        "maximum_outdoor_temperature_heating": 18.0,
        "protection_temperature": 12.0,
        "outdoor_temperature": 6.39,
        "outdoor_temperature_mode": "expected_average_48h",
        "service_mode": "standby",
        "fan": True,
        "emergency_heating": False,
        "mode_timer_until": "2009-01-02T00:00:00+00:00",
        "fan_timer_until": "unlimited",
        "capabilities": 51,
        "connected_inputs": 0,
        "connected_parameters": 0,
        "controlled_by_logic": [],
    }
    assert {name: attrs.get(name) for name in expected} == expected
    assert "emergency_heating_timer_until" not in attrs


async def test_missing_values_are_left_out(controller):
    attrs = await (await controller()).feed(
        actualOutdoorTemp=-1000.0, maximumTempHeating=float("nan"), demandHeat=101.0, threshold=-1.0
    )
    for name in (
        "heat_demand_percent", "cool_demand_percent", "threshold",
        "outdoor_temperature", "maximum_outdoor_temperature_heating", "mode", "fan", "room_controllers",
    ):
        assert name not in attrs


async def test_limits(controller):
    ctrl = await controller()
    assert await ctrl.call("set_outdoor_temperature_limits", maximum_heating=20) == [
        (ctrl.uuid, "setMaximumTempHeating/20.000000")
    ]
    assert await ctrl.call("set_outdoor_temperature_limits", minimum_cooling=16.5, maximum_heating=20) == [
        (ctrl.uuid, "setMinimumTempCooling/16.500000"),
        (ctrl.uuid, "setMaximumTempHeating/20.000000"),
    ]


@pytest.mark.parametrize("data", [{}, {"minimum_cooling": "nan"}, {"maximum_heating": "inf"}])
async def test_invalid_limits(controller, data):
    ctrl = await controller()
    with pytest.raises(vol.Invalid):
        await ctrl.call("set_outdoor_temperature_limits", **data)
    assert ctrl.sent == []


async def test_cooling_limit_below_protection_temperature_sends_nothing(controller):
    ctrl = await controller()
    await ctrl.feed(protectionTemp=12.0)
    with pytest.raises(ServiceValidationError, match="protection"):
        await ctrl.call("set_outdoor_temperature_limits", minimum_cooling=11, maximum_heating=20)
    assert ctrl.sent == []


@pytest.mark.parametrize(
    ("details", "attribute", "action", "data"),
    [
        ({"connectedInputs": 1}, "operating_mode", "set_climate_controller_mode", {"mode": "off"}),
        ({"connectedInputs": 1}, "operating_mode", "start_climate_controller_mode_timer",
         {"mode": "off", "until": "2100-01-01 00:00:00", "mode_after": "auto"}),
        ({"connectedInputs": 1}, "operating_mode", "stop_climate_controller_mode_timer", {"mode_after": "auto"}),
        ({"connectedParameters": 32}, "minimum_outdoor_temperature_cooling",
         "set_outdoor_temperature_limits", {"maximum_heating": 20, "minimum_cooling": 15}),
        ({"connectedParameters": 64}, "maximum_outdoor_temperature_heating",
         "set_outdoor_temperature_limits", {"minimum_cooling": 15, "maximum_heating": 20}),
    ],
)
async def test_values_set_by_logic_are_refused(controller, details, attribute, action, data):
    ctrl = await controller(**details)
    assert (await ctrl.feed(mode=1.0))["controlled_by_logic"] == [attribute]
    with pytest.raises(ServiceValidationError, match="logic"):
        await ctrl.call(action, **data)
    assert ctrl.sent == []


async def test_threshold_set_by_logic(controller):
    ctrl = await controller(connectedParameters=2)
    assert (await ctrl.feed(mode=1.0))["controlled_by_logic"] == ["threshold"]


async def test_older_controller_without_the_states_is_refused(controller):
    ctrl = await controller(None, "ClimateController", states=("autoMode", "controls"))
    with pytest.raises(ServiceValidationError, match="does not report"):
        await ctrl.call("set_climate_controller_mode", mode="auto")
    with pytest.raises(ServiceValidationError, match="does not report"):
        await ctrl.call("set_outdoor_temperature_limits", maximum_heating=20)
    with pytest.raises(ServiceValidationError, match="does not report"):
        await ctrl.call("stop_climate_controller_mode_timer", mode_after="auto")


async def test_other_sensors_are_refused(hass, controller):
    ctrl = await controller()
    other = next(
        e.entity_id for e in er.async_get(hass).entities.values()
        if e.platform == "loxone" and e.domain == "sensor" and hass.states.get(e.entity_id)
        and "heat_demand" not in hass.states.get(e.entity_id).attributes
    )
    with pytest.raises(ServiceValidationError, match="is not a Loxone"):
        await ctrl.call("set_climate_controller_mode", target=other, mode="auto")


async def test_device_target_skips_the_other_sensors_of_the_controller(
    hass, controller, mock_connection, mock_entry
):
    ctrl = await controller()
    registry = er.async_get(hass)
    demand = registry.async_get_entity_id("sensor", "loxone", f"{ctrl.uuid}-heat-demand-percent")
    registry.async_update_entity(demand, disabled_by=None)
    assert await hass.config_entries.async_reload(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(demand) is not None
    before = len(mock_connection.sent)
    await hass.services.async_call(
        "loxone", "set_climate_controller_mode",
        {"device_id": registry.async_get(ctrl.id).device_id, "mode": "heating"}, blocking=True,
    )
    await hass.async_block_till_done()
    assert [(c["uuid"], c["value"]) for c in mock_connection.sent[before:]] == [(ctrl.uuid, "setMode/2")]


async def test_refused_command_is_an_error(controller):
    ctrl = await controller()
    ctrl.reply_code = 500
    with pytest.raises(HomeAssistantError, match="refused setMode/0"):
        await ctrl.call("set_climate_controller_mode", mode="off")


async def test_missing_answer_is_an_error(controller, monkeypatch):
    ctrl = await controller()
    ctrl.reply_code = None
    monkeypatch.setattr(climate_controller, "REPLY_TIMEOUT", 0.01)
    with pytest.raises(HomeAssistantError, match="did not answer"):
        await ctrl.call("set_climate_controller_mode", mode="off")
