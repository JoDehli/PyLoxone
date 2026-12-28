"""WallboxManager against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "wm000000-0000-0000-ffff000000000001"
DETAILS = {"nodes": [{"uuid": "n1", "nodeType": "Group", "title": "Garage", "actualState": "actual0",
                      "limitedByState": "limitedBy0", "nodes": [{"uuid": "n2", "title": "Box 1"}]}]}


async def test_totals_and_root_nodes():
    control = make_control("WallboxManager", UUID, ["Cp", "Ap", "Peco", "Pmax", "priceHour", "actual0", "limitedBy0"],
                           details=DETAILS, name="Wallboxes")
    sensors = build(Platform.SENSOR, control).by_key()
    assert {"actual0", "limitedby0", "used-power"} <= set(sensors)
    assert sensors["actual0"].name == "Wallboxes Garage assigned power"
    await push(list(sensors.values()), Cp=7.2, actual0=11, limitedBy0=0b1001)
    assert sensors["used-power"].native_value == 7.2
    assert sensors["actual0"].native_value == 11
    assert sensors["limitedby0"].native_value == "eco, pmax"
    await push(list(sensors.values()), limitedBy0=0)
    assert sensors["limitedby0"].native_value == "none"
