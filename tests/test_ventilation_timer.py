"""Reason and timer of a Ventilation, and the action that starts a timer."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace

import pytest
import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from custom_components.loxone.fan import LoxoneVentilation, ventilation_timer_end

STATES = {"speed": "s", "mode": "m", "ventReason": "r", "overwriteUntil": "u", "stoppedBy": "b"}
MODES = [{"name": "Exhaust", "id": 1}, {"name": "Heat exchanger", "id": 2}]


def _fan(states=STATES, **values):
    fan = LoxoneVentilation(
        name="Ventilation",
        uuidAction="uuid",
        room="",
        type="ventilation",
        details={"modes": MODES},
        states=states,
        isSecured=False,
    )
    fan.entity_id = "fan.ventilation"
    fan._stateAttribValues = {states[name]: value for name, value in values.items()}
    sent = []
    fan.hass = SimpleNamespace(bus=SimpleNamespace(fire=lambda domain, data: sent.append(data["value"])))
    return fan, sent


@pytest.fixture
async def berlin():
    before = dt_util.get_default_time_zone()
    dt_util.set_default_time_zone(await dt_util.async_get_time_zone("Europe/Berlin"))
    yield
    dt_util.set_default_time_zone(before)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (1798909200.0, "2027-01-02T18:00:00+01:00"),
        ("1798909200", "2027-01-02T18:00:00+01:00"),
        (0, None),
        (None, None),
        ("x", None),
        (float("nan"), None),
        (float("inf"), None),
        (1e30, None),
    ],
)
async def test_timer_end(berlin, value, expected):
    assert ventilation_timer_end(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0.0, "basic"), (1, "humidity"), (3, "air_quality"), (7.0, "manual"), (10, "frost_protection"), (99, None)],
)
def test_reason(value, expected):
    fan, _ = _fan(ventReason=value)
    assert fan.extra_state_attributes["ventilation_reason"] == expected


def test_attributes_are_empty_before_the_first_value():
    attributes = _fan()[0].extra_state_attributes
    assert [attributes[name] for name in ("ventilation_reason", "timer_until", "stopped_by")] == [None] * 3


def test_stopped_by():
    assert _fan(stoppedBy="Kitchen hood")[0].extra_state_attributes["stopped_by"] == "Kitchen hood"
    assert _fan(stoppedBy="")[0].extra_state_attributes["stopped_by"] is None


def test_no_attributes_without_the_states():
    attributes = _fan(states={"speed": "s", "mode": "m"})[0].extra_state_attributes
    assert not {"ventilation_reason", "timer_until", "stopped_by"} & attributes.keys()


@pytest.mark.parametrize(
    ("values", "data", "expected"),
    [
        ({"speed": 60, "mode": 2}, {}, "setTimer/1800/60/2/-1"),
        ({"speed": 60, "mode": 2}, {"percentage": 80}, "setTimer/1800/80/2/-1"),
        ({"speed": 60, "mode": 2}, {"preset_mode": "Exhaust"}, "setTimer/1800/60/1/-1"),
        # Off for this time.
        ({"speed": 60, "mode": 2}, {"percentage": 0}, "setTimer/1800/0/2/-1"),
        ({"speed": 0, "mode": 2}, {}, "setTimer/1800/30/2/-1"),
        ({}, {"percentage": 50, "preset_mode": "Exhaust"}, "setTimer/1800/50/1/-1"),
        ({"speed": 0, "mode": 2, "ventReason": 5}, {"percentage": 50}, "setTimer/1800/50/2/-1"),
    ],
)
async def test_start_timer(values, data, expected):
    fan, sent = _fan(**values)
    await fan.async_start_timer(timedelta(minutes=30), **data)
    assert sent == [expected]


@pytest.mark.parametrize(
    ("values", "data", "message"),
    [
        ({"speed": 0, "mode": 2, "ventReason": 4}, {}, "stopped"),
        ({"speed": 0, "mode": 2, "ventReason": 10}, {}, "frost_protection"),
        ({"speed": 60}, {}, "not known yet"),
        ({"speed": 60, "mode": 2}, {"preset_mode": "Auto"}, "Exhaust, Heat exchanger"),
    ],
)
async def test_start_timer_is_refused(values, data, message):
    fan, sent = _fan(**values)
    with pytest.raises(ServiceValidationError, match=message):
        await fan.async_start_timer(timedelta(minutes=30), **data)
    assert sent == []


@pytest.mark.parametrize("data", [{"duration": "00:00:00"}, {"duration": "00:10:00", "percentage": 101}, {}])
async def test_action_checks_its_fields(hass, mock_connection, mock_entry, setup_loxone_entry, data):
    await setup_loxone_entry(mock_entry)
    (entity_id,) = hass.states.async_entity_ids("fan")
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            "loxone", "start_ventilation_timer", {"entity_id": entity_id, **data}, blocking=True
        )


async def test_action_sends_the_command(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    (entity_id,) = hass.states.async_entity_ids("fan")
    sent = []
    hass.bus.async_listen("loxone_send", lambda event: sent.append(event.data["value"]))
    fan = hass.data["fan"].get_entity(entity_id)
    fan._stateAttribValues[fan._stateAttribUuids["mode"]] = 2.0
    await hass.services.async_call(
        "loxone",
        "start_ventilation_timer",
        {"entity_id": entity_id, "duration": {"minutes": 45}, "percentage": 70},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert sent == ["setTimer/2700/70/2/-1"]
