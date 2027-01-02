"""StatusMonitor: one sensor with the most important status, the rest as attributes."""

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.const import DOMAIN


@pytest.fixture
def control(loxapp3):
    return next(c for c in loxapp3["controls"].values() if c["type"] == "StatusMonitor")


@pytest.fixture
async def monitor(hass, mock_connection, mock_entry, setup_loxone_entry, control, request):
    for status, values in getattr(request, "param", {}).items():
        control["details"]["status"].setdefault(status, {}).update(values)
    await setup_loxone_entry(mock_entry)

    class Monitor:
        entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, control["uuidAction"])

        async def feed(self, **states):
            for name, value in states.items():
                mock_connection.feed(control["states"][name], value)
            await hass.async_block_till_done()
            return hass.states.get(self.entity_id)

    return Monitor()


async def test_most_important_status(monitor):
    # The priorities in the structure: Open 0, Tilted 1, Closed 2.
    state = await monitor.feed(numState0=1.0, numState1=1.0, numState2=2.0, numDef=0.0, inputStates="0,2,0,1")
    assert state.state == "Open"
    assert state.attributes["summary"] == "2 Open, 1 Tilted, 1 Closed"
    assert state.attributes["counts"] == {"Open": 2, "Tilted": 1, "Closed": 1}
    assert state.attributes["undefined_count"] == 0
    state = await monitor.feed(numState2=0.0)
    assert state.state == "Tilted"
    state = await monitor.feed(numState1=0.0)
    assert state.state == "Closed"


async def test_inputs(monitor):
    state = await monitor.feed(inputStates="2,10,255,0")
    assert state.attributes["inputs"] == [
        {"name": "Window", "room": "Parlour", "install_place": "North", "status": "Open"},
        {"name": "Terrace Door", "room": "Kitchen", "install_place": None, "status": None},
        {"name": "Cellar Monitor", "room": None, "install_place": None, "status": "unconfigured"},
        {"name": "Skylight", "room": "Bedroom", "install_place": None, "status": "Closed"},
    ]
    # Fewer values than inputs, and one that is not a number.
    state = await monitor.feed(inputStates="2,x")
    assert [item["status"] for item in state.attributes["inputs"]] == ["Open", None, None, None]


async def test_unknown_until_the_first_value(hass, monitor):
    state = hass.states.get(monitor.entity_id)
    assert state.state == "unknown"
    assert state.attributes["summary"] is None
    assert state.attributes["counts"] == {"Open": None, "Tilted": None, "Closed": None}
    assert state.attributes["undefined_count"] is None


async def test_only_inputs_without_a_status(monitor):
    state = await monitor.feed(numState0=0.0, numState1=0.0, numState2=0.0, numDef=4.0)
    assert state.state == "unknown"
    assert state.attributes["summary"] == ""
    assert state.attributes["undefined_count"] == 4


@pytest.mark.parametrize("monitor", [{"status3": {"id": 10, "name": "Fault", "prio": 3}}], indirect=True)
async def test_default_status_with_a_name(monitor):
    state = await monitor.feed(numDef=1.0, inputStates="10,0,0,0")
    assert state.state == "Fault"
    assert state.attributes["counts"]["Fault"] == 1
    assert state.attributes["undefined_count"] == 0
    assert state.attributes["inputs"][0]["status"] == "Fault"


@pytest.mark.parametrize("monitor", [{"status0": {"name": "Open"}, "status2": {"name": ""}}], indirect=True)
async def test_same_name_and_no_name(monitor):
    # id 0 is called "Open" too, id 2 has no name.
    state = await monitor.feed(numState0=1.0, numState2=3.0)
    assert state.state == "Open"
    assert state.attributes["counts"] == {"Tilted": None, "Open": 1}


async def test_inputs_are_not_recorded(hass, monitor):
    assert "inputs" in hass.states.get(monitor.entity_id).state_info["unrecorded_attributes"]
