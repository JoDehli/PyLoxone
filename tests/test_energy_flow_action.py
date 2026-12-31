"""The ``loxone.get_energy_flow`` action.

The replies follow the structure file 17.0, section "EnergyFlowMonitor". Their
field names were confirmed on a Miniserver (firmware 17.3.12.11), except for
the storage level.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pyloxone_api.exceptions import (LoxoneCommandError, LoxoneConnectionError,
                                     LoxoneTimeOutError, LoxoneTokenError)

from custom_components.loxone.const import DOMAIN

UUID = "5e1ec705-0001-4a7b-9c3d-1a2b3c4d5f01"
GRID, SOLAR, FLOOR, KITCHEN = (f"5e1ec705-00{i}-4a7b-9c3d-1a2b3c4d5f{i}" for i in (20, 21, 22, 23))
DAY = {"Import": 4.1, "Export": 9.6, "Production": 28.4}
NODE_VALUES = {GRID: {"total": 4.1, "totalNeg": 9.6}}


@pytest.fixture
async def ask(hass, mock_connection, mock_entry, setup_loxone_entry):
    """Call the action; ``ask.command`` is the library method."""
    await setup_loxone_entry(mock_entry)
    entity_id = next(s.entity_id for s in hass.states.async_all("sensor") if s.attributes.get("uuid") == UUID)
    command = AsyncMock(side_effect=[DAY, NODE_VALUES])
    hass.data[DOMAIN][mock_entry.entry_id].api.http_command = command

    async def call(**data):
        if "uuid" not in data:
            data.setdefault("device", entity_id)
        return await hass.services.async_call(
            DOMAIN, "get_energy_flow", data, blocking=True, return_response=True
        )

    call.command = command
    return call


async def test_totals_and_top_level_nodes(ask):
    assert await ask(period="day") == {
        "period": "day",
        "unit": "kWh",
        "values": DAY,
        "nodes": NODE_VALUES,
    }
    assert [c.args for c in ask.command.await_args_list] == [
        (UUID, "get/day"),
        (UUID, f"getNodeValue/day/{GRID},{SOLAR},{FLOOR}"),
    ]


async def test_power_now_is_the_default(ask):
    response = await ask(uuid=UUID)
    assert (response["period"], response["unit"]) == ("actual", "kW")


async def test_chosen_nodes_inside_a_group(ask):
    await ask(period="week", nodes=[KITCHEN, KITCHEN])
    assert ask.command.await_args.args == (UUID, f"getNodeValue/week/{KITCHEN}")


async def test_no_nodes_means_no_second_request(ask):
    assert (await ask(period="day", nodes=[]))["nodes"] == {}
    ask.command.assert_awaited_once_with(UUID, "get/day")


async def test_doubled_commas_are_repaired(ask):
    ask.command.side_effect = [DAY, f'{{"{GRID}": {{"total": 1}},,"{SOLAR}": {{"total": 2}}}}']
    assert (await ask(period="day"))["nodes"] == {GRID: {"total": 1}, SOLAR: {"total": 2}}


@pytest.mark.parametrize("reply", ["not json", "5", [1], ""])
async def test_unusable_reply_is_an_error(ask, reply):
    ask.command.side_effect = [reply]
    with pytest.raises(HomeAssistantError, match="no usable"):
        await ask(period="day")


@pytest.mark.parametrize(
    "error",
    [
        LoxoneCommandError(401, "refused"),
        LoxoneConnectionError("Not connected"),
        LoxoneTimeOutError("No reply"),
        LoxoneTokenError("No valid token"),
    ],
)
async def test_library_errors_are_reported_and_not_retried(ask, error):
    ask.command.side_effect = error
    with pytest.raises(HomeAssistantError, match="Could not get the energy flow"):
        await ask(period="day")
    assert ask.command.await_count == 1


@pytest.mark.parametrize("data", [{}, {"uuid": ""}])
async def test_missing_target_is_a_clear_error(hass, ask, data):
    with pytest.raises(ServiceValidationError, match="'device' or 'uuid'"):
        await hass.services.async_call(
            DOMAIN, "get_energy_flow", data, blocking=True, return_response=True
        )
    ask.command.assert_not_awaited()


async def test_wrong_input_sends_nothing(ask):
    with pytest.raises(ServiceValidationError, match="not an energy flow monitor"):
        await ask(uuid="5e1ec703-0001-4a7b-9c3d-1a2b3c4d5e81")  # a load manager
    # A node ends up in the command, so only nodes of the monitor are accepted.
    with pytest.raises(ServiceValidationError, match="Unknown nodes"):
        await ask(nodes=["x/off"])
    with pytest.raises(vol.Invalid):
        await ask(period="decade")
    ask.command.assert_not_awaited()
