"""StatusMonitor against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "sm000000-0000-0000-ffff000000000001"
DETAILS = {
    "inputs": [{"name": "Window kitchen", "room": "r1"}, {"name": "Window bath", "room": "r2"}],
    "status": {"0": {"name": "Open", "prio": 0, "id": 0}, "1": {"name": "Closed", "prio": 1, "id": 1}},
}


async def test_status_counts_and_inputs():
    control = make_control("StatusMonitor", UUID, ["numState0", "numState1", "numDef", "inputStates"],
                           details=DETAILS, name="Windows")
    sensors = build(Platform.SENSOR, control).by_key()
    assert set(sensors) == {"status-0", "status-1", ""}
    assert sensors["status-0"].name == "Windows Open"
    await push(list(sensors.values()), numState0=1, numState1=1, inputStates="1,0")
    assert sensors["status-0"].native_value == 1
    assert sensors[""].native_value == 2
    assert [i["status"] for i in sensors[""].extra_state_attributes["inputs"]] == ["Closed", "Open"]
