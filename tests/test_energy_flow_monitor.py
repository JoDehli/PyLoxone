"""EnergyFlowMonitor (EFM) against the structure file 17.3."""

import pytest

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "ee000000-0000-0000-ffff000000000003"
DETAILS = {
    "actualFormat": "%.3f kW",
    "nodes": [
        {"uuid": "n1", "nodeType": "Grid", "title": "Grid", "actualEfmState": "actual0"},
        {"uuid": "n2", "nodeType": "Load", "title": "House", "actualEfmState": "actual1",
         "nodes": [{"uuid": "n3", "title": "Kitchen"}]},
        {"uuid": "n4", "nodeType": "Group", "title": "No live state"},
    ],
}


@pytest.mark.parametrize("control_type", ["EnergyFlowMonitor", "EFM"])
async def test_power_prices_and_root_nodes(control_type):
    control = make_control(control_type, UUID, ["Ppwr", "Gpwr", "Spwr", "Pre", "Pri", "CO2", "actual0", "actual1"],
                           details=DETAILS)
    sensors = build(Platform.SENSOR, control).by_key()
    assert set(sensors) == {"export-price", "import-price", "co2", "production-power", "grid-power",
                            "storage-power", "actual0", "actual1"}
    await push(list(sensors.values()), Ppwr=4.2, Gpwr=-1.1, actual1=2.5, Pri=0.31)
    assert sensors["production-power"].native_value == 4.2
    assert sensors["production-power"].native_unit_of_measurement == "kW"
    assert sensors["production-power"].device_class == SensorDeviceClass.POWER
    assert sensors["actual1"].name == f"{control_type} House"
    assert sensors["actual1"].native_value == 2.5
    assert sensors["import-price"].native_value == 0.31
