"""SpotPriceOptimizer: one sensor for the price, the automation as attributes and three actions."""

import asyncio
from unittest.mock import AsyncMock

import pytest
import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError, ServiceNotSupported, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pyloxone_api.exceptions import LoxoneCommandError, LoxoneConnectionError, LoxoneTimeOutError

from custom_components.loxone.const import DOMAIN


@pytest.fixture
def control(loxapp3):
    return next(c for c in loxapp3["controls"].values() if c["type"] == "SpotPriceOptimizer")


@pytest.fixture
async def optimizer(hass, mock_connection, mock_entry, setup_loxone_entry, control, request):
    control["details"].update(getattr(request, "param", {}))
    await setup_loxone_entry(mock_entry)
    command = AsyncMock(return_value=[])
    hass.data[DOMAIN][mock_entry.entry_id].api.http_command = command

    class Optimizer:
        entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, control["uuidAction"])
        http = command

        async def feed(self, **states):
            for name, value in states.items():
                mock_connection.feed(control["states"][name], value)
            await hass.async_block_till_done()
            return hass.states.get(self.entity_id)

        async def call(self, action, entity_id=None, **data):
            await hass.services.async_call(
                DOMAIN, action, {"entity_id": entity_id or self.entity_id, **data}, blocking=True
            )
            for _ in range(10):
                await asyncio.sleep(0)
            return [(command["uuid"], command["value"]) for command in mock_connection.sent]

        async def forecast(self, **data):
            if "uuid" not in data:
                data.setdefault("device", self.entity_id)
            return await hass.services.async_call(
                DOMAIN, "get_price_forecast", data, blocking=True, return_response=True
            )

    return Optimizer()


async def test_price(optimizer):
    state = await optimizer.feed(current=0.2479, active=1.0, currentPriceCategory=1.0, manualMax=0.4)
    assert float(state.state) == 0.2479
    assert state.attributes["unit_of_measurement"] == "€/kWh"
    assert state.attributes["state_class"] == "measurement"
    assert state.attributes["active"] is True
    assert state.attributes["price_level"] == "very_low"
    assert state.attributes["maximum_price"] == 0.4


async def test_negative_price(optimizer):
    assert float((await optimizer.feed(current=-0.012)).state) == -0.012


@pytest.mark.parametrize(
    ("value", "level"), [(0, None), (1, "very_low"), (2, "low"), (3, "high"), (4, "very_high"), (9, None)]
)
async def test_price_levels(optimizer, value, level):
    assert (await optimizer.feed(currentPriceCategory=float(value))).attributes["price_level"] == level


async def test_cycle(optimizer):
    # Seconds since 2009 in UTC: 2027-01-04 10:00 and 22:00.
    start, end = (
        (dt_util.parse_datetime(f"2027-01-04T{hour}:00:00+00:00") - dt_util.parse_datetime("2009-01-01T00:00:00+00:00"))
        .total_seconds()
        for hour in (10, 22)
    )
    attributes = (await optimizer.feed(demand=3.0, period=12.0, cycleFrom=start, cycleUntil=end, active=0.0)).attributes
    assert attributes["cycle_running"] is True
    assert attributes["active"] is False
    assert (attributes["demand"], attributes["period"]) == (3, 12)
    times = [dt_util.parse_datetime(attributes[name]) for name in ("cycle_from", "cycle_until")]
    assert [dt_util.as_utc(time).isoformat() for time in times] == [
        "2027-01-04T10:00:00+00:00",
        "2027-01-04T22:00:00+00:00",
    ]
    attributes = (await optimizer.feed(cycleFrom=0.0, cycleUntil=0.0)).attributes
    assert attributes["cycle_running"] is False
    assert attributes["cycle_from"] is None


async def test_unknown_until_the_first_value(hass, optimizer):
    state = hass.states.get(optimizer.entity_id)
    assert state.state == "unknown"
    for name in ("active", "price_level", "cycle_running", "cycle_from", "demand"):
        assert state.attributes[name] is None
    assert state.attributes["has_automation"] is True


async def test_unreadable_values_are_ignored(optimizer):
    await optimizer.feed(current=0.2)
    for value in ("x", float("nan")):
        assert float((await optimizer.feed(current=value)).state) == 0.2


async def test_start(optimizer, control):
    await optimizer.feed(demand=3.0, period=12.0)
    uuid = control["uuidAction"]
    assert await optimizer.call("start_price_cycle") == [(uuid, "start/3/12")]
    assert (await optimizer.call("start_price_cycle", demand=1.5, period=8))[-1] == (uuid, "start/1.5/8")
    assert (await optimizer.call("start_price_cycle", demand=5))[-1] == (uuid, "start/5/12")


@pytest.mark.parametrize("data", [{"demand": 12}, {"demand": 13}, {"period": 2}])
async def test_demand_must_be_less_than_the_period(optimizer, mock_connection, data):
    await optimizer.feed(demand=3.0, period=12.0)
    with pytest.raises(ServiceValidationError, match="must be less"):
        await optimizer.call("start_price_cycle", **data)
    assert mock_connection.sent == []


async def test_start_needs_values(optimizer, mock_connection):
    await optimizer.feed(demand=0.0, period=12.0)
    with pytest.raises(ServiceValidationError, match="no demand"):
        await optimizer.call("start_price_cycle")
    with pytest.raises(vol.Invalid):
        await optimizer.call("start_price_cycle", demand=0)
    assert mock_connection.sent == []


@pytest.mark.parametrize("optimizer", [{"demandByLogic": True, "periodByLogic": True}], indirect=True)
async def test_values_set_by_logic(optimizer, control):
    with pytest.raises(ServiceValidationError, match="not known yet"):
        await optimizer.call("start_price_cycle")
    await optimizer.feed(demand=3.0, period=12.0)
    for data in ({"demand": 2}, {"period": 6}):
        with pytest.raises(ServiceValidationError, match="by the logic"):
            await optimizer.call("start_price_cycle", **data)
    assert await optimizer.call("start_price_cycle") == [(control["uuidAction"], "start/0/12")]


@pytest.mark.parametrize("optimizer", [{"hasAutomation": False}], indirect=True)
async def test_no_start_without_an_output(optimizer, mock_connection):
    await optimizer.feed(demand=3.0, period=12.0)
    with pytest.raises(ServiceValidationError, match="output O"):
        await optimizer.call("start_price_cycle")
    assert mock_connection.sent == []


async def test_cancel(optimizer, control):
    assert await optimizer.call("cancel_price_cycle") == [(control["uuidAction"], "cancel")]


@pytest.mark.parametrize("action", ["start_price_cycle", "cancel_price_cycle"])
async def test_other_sensors_do_not_have_the_actions(hass, optimizer, loxapp3, mock_connection, action):
    clock = next(c for c in loxapp3["controls"].values() if c["type"] == "AlarmClock")
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, clock["uuidAction"])
    with pytest.raises(ServiceNotSupported):
        await optimizer.call(action, entity_id)
    assert mock_connection.sent == []


# As in the specification; the times are Unix timestamps.
LATER = {"u": "a", "v": 24.795, "s": 1668513600, "e": 1668517200, "planned": True}
FIRST = {"u": "a", "v": "21.5", "s": 1668510000, "e": 1668513600}


@pytest.mark.parametrize("by", ["device", "uuid"])
async def test_forecast(optimizer, control, by):
    optimizer.http.return_value = [LATER, FIRST]
    answer = await optimizer.forecast(**({"uuid": control["uuidAction"]} if by == "uuid" else {}))
    optimizer.http.assert_awaited_once_with(control["uuidAction"], "getForecasts")
    assert answer["unit"] == "€/kWh"
    assert [(p["price"], p["planned"]) for p in answer["prices"]] == [(21.5, False), (24.795, True)]
    first = answer["prices"][0]
    assert dt_util.parse_datetime(first["start"]).timestamp() == 1668510000
    assert dt_util.parse_datetime(first["end"]).timestamp() == 1668513600


async def test_cheapest_prices(optimizer, control):
    await optimizer.forecast(demand=3, period=12)
    optimizer.http.assert_awaited_once_with(control["uuidAction"], "getCheapestForecasts/3/12")


@pytest.mark.parametrize("data", [{"demand": 3}, {"period": 12}, {"demand": 12, "period": 12}])
async def test_wrong_hours_ask_nothing(optimizer, data):
    with pytest.raises(ServiceValidationError):
        await optimizer.forecast(**data)
    optimizer.http.assert_not_awaited()


@pytest.mark.parametrize("reply", [[], ""])
async def test_no_prices(optimizer, reply):
    optimizer.http.return_value = reply
    assert (await optimizer.forecast())["prices"] == []


@pytest.mark.parametrize("reply", ["x", {"a": 1}, [1], [{"v": 1}], [{"v": "x", "s": 1, "e": 2}]])
async def test_unusable_reply(optimizer, reply):
    optimizer.http.return_value = reply
    with pytest.raises(HomeAssistantError, match="no usable"):
        await optimizer.forecast()


@pytest.mark.parametrize("error", [LoxoneCommandError(404, "x"), LoxoneConnectionError("x"), LoxoneTimeOutError("x")])
async def test_library_errors_are_reported(optimizer, error):
    optimizer.http.side_effect = error
    with pytest.raises(HomeAssistantError, match="Could not get the prices"):
        await optimizer.forecast()


async def test_forecast_only_of_an_optimizer(hass, optimizer, loxapp3):
    clock = next(c for c in loxapp3["controls"].values() if c["type"] == "AlarmClock")
    with pytest.raises(ServiceValidationError, match="not a spot price optimizer"):
        await optimizer.forecast(uuid=clock["uuidAction"])
    with pytest.raises(ServiceValidationError, match="'device' or 'uuid'"):
        await hass.services.async_call(DOMAIN, "get_price_forecast", {}, blocking=True, return_response=True)
    optimizer.http.assert_not_awaited()
