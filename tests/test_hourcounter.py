"""Hourcounter: one sensor for the operating time, the maintenance as attributes and an action."""

import asyncio

import pytest
from homeassistant.exceptions import ServiceNotSupported, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.const import DOMAIN


@pytest.fixture
def control(loxapp3):
    return next(c for c in loxapp3["controls"].values() if c["type"] == "Hourcounter")


@pytest.fixture
async def counter(hass, mock_connection, mock_entry, setup_loxone_entry, control):
    await setup_loxone_entry(mock_entry)

    class Counter:
        entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, control["uuidAction"])

        async def feed(self, **states):
            for name, value in states.items():
                mock_connection.feed(control["states"][name], value)
            await hass.async_block_till_done()
            return hass.states.get(self.entity_id)

        async def reset(self, entity_id=None):
            await hass.services.async_call(
                DOMAIN, "reset_maintenance_counter", {"entity_id": entity_id or self.entity_id}, blocking=True
            )
            for _ in range(10):
                await asyncio.sleep(0)
            return [(command["uuid"], command["value"]) for command in mock_connection.sent]

    return Counter()


async def test_operating_time_and_maintenance(counter):
    state = await counter.feed(
        total=9000.0, active=0.0, overdue=0.0, maintenanceInterval=360000.0, remaining=351000.0, overdueSince=0.0
    )
    assert float(state.state) == 2.5
    attributes = state.attributes
    assert attributes["unit_of_measurement"] == "h"
    assert attributes["device_class"] == "duration"
    assert attributes["state_class"] == "total_increasing"
    assert attributes["active"] is False
    assert attributes["maintenance_due"] is False
    assert attributes["maintenance_interval"] == 360000
    assert attributes["maintenance_remaining"] == 351000
    assert attributes["maintenance_overdue"] == 0


async def test_overdue(counter):
    state = await counter.feed(overdue=1.0, remaining=0.0, overdueSince=120.0)
    assert state.attributes["maintenance_due"] is True
    assert state.attributes["maintenance_overdue"] == 120


async def test_unknown_until_the_first_value(hass, counter):
    state = hass.states.get(counter.entity_id)
    assert state.state == "unknown"
    assert state.attributes["maintenance_due"] is None


async def test_once_a_minute_while_running(counter):
    await counter.feed(active=1.0, total=3600.0)
    state = await counter.feed(total=3659.0)
    assert float(state.state) == 1.0
    state = await counter.feed(total=3660.0)
    assert float(state.state) == pytest.approx(3660 / 3600)
    await counter.feed(total=3690.0)
    # The exact value as soon as it stops, and for a value that arrives later.
    state = await counter.feed(active=0.0)
    assert float(state.state) == pytest.approx(3690 / 3600)
    state = await counter.feed(total=3691.0)
    assert float(state.state) == pytest.approx(3691 / 3600)


async def test_unreadable_values_are_ignored(counter):
    await counter.feed(total=3600.0)
    for value in ("x", float("nan")):
        state = await counter.feed(total=value)
        assert float(state.state) == 1.0


async def test_reset(counter, control):
    await counter.feed(maintenanceInterval=360000.0)
    assert await counter.reset() == [(control["uuidAction"], "reset")]


async def test_reset_needs_an_interval(counter, mock_connection):
    await counter.feed(maintenanceInterval=0.0)
    with pytest.raises(ServiceValidationError):
        await counter.reset()
    assert mock_connection.sent == []


async def test_other_sensors_have_no_reset(hass, counter, loxapp3, mock_connection):
    clock = next(c for c in loxapp3["controls"].values() if c["type"] == "AlarmClock")
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, clock["uuidAction"])
    with pytest.raises(ServiceNotSupported):
        await counter.reset(entity_id)
    assert mock_connection.sent == []
