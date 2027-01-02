"""Sequential: a select with the sequences and "off"."""

import asyncio

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.const import DOMAIN
from custom_components.loxone.controls.sequential import _sequence_ids


@pytest.fixture
def control(loxapp3):
    return next(c for c in loxapp3["controls"].values() if c["type"] == "Sequential")


@pytest.fixture
async def sequential(hass, mock_connection, mock_entry, setup_loxone_entry, control):
    await setup_loxone_entry(mock_entry)

    class Sequential:
        entity_id = er.async_get(hass).async_get_entity_id("select", DOMAIN, control["uuidAction"])

        async def feed(self, name, value):
            mock_connection.feed(control["states"][name], value)
            await hass.async_block_till_done()
            return hass.states.get(self.entity_id)

        async def select(self, option):
            await hass.services.async_call(
                "select", "select_option", {"entity_id": self.entity_id, "option": option}, blocking=True
            )
            for _ in range(10):
                await asyncio.sleep(0)
            return [(command["uuid"], command["value"]) for command in mock_connection.sent]

    return Sequential()


async def test_running_sequence(hass, sequential):
    state = hass.states.get(sequential.entity_id)
    assert state.state == "unknown"
    assert state.attributes["options"] == ["off", "Lawn", "Flower Beds"]
    assert (await sequential.feed("activeSequence", 8.0)).state == "Flower Beds"
    assert (await sequential.feed("activeSequence", "x")).state == "Flower Beds"
    assert (await sequential.feed("activeSequence", 0.0)).state == "off"
    # A sequence that is not in the structure file.
    assert (await sequential.feed("activeSequence", 5.0)).state == "unknown"


@pytest.mark.parametrize(("option", "number"), [("Lawn", 4), ("Flower Beds", 8), ("off", 0)])
async def test_select(sequential, control, option, number):
    assert await sequential.select(option) == [(control["uuidAction"], f"triggerSequence/{number}")]


async def test_unknown_option(sequential, mock_connection):
    with pytest.raises(ServiceValidationError):
        await sequential.select("Roof")
    assert mock_connection.sent == []


async def test_locked(sequential, mock_connection):
    await sequential.feed("jLocked", '{"locked": 1, "reason": "Holiday"}')
    with pytest.raises(HomeAssistantError, match="locked"):
        await sequential.select("Lawn")
    assert mock_connection.sent == []


@pytest.mark.parametrize(
    ("sequences", "ids"),
    [
        (None, {"off": 0}),
        ([{"id": 1, "name": "A"}, {"id": 2, "name": "A"}], {"off": 0, "A": 1, "A (2)": 2}),
        ([{"id": 1, "name": "off"}, {"id": 2, "name": ""}], {"off": 0, "off (1)": 1, "2": 2}),
    ],
)
def test_options_are_unique(sequences, ids):
    assert _sequence_ids({"sequences": sequences}) == ids
