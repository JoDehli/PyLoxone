"""Meter sub-sensor setup against the Loxone structure file spec.

The setup loop in ``sensor.py`` maps each Meter state (actual/total/totalNeg/
storage) to a format key in ``details``. Per spec each value format exists
twice - once for the generally formatted value and once specifically for the
negative total: ``[totalFormatNeg]`` (docs/1700_Structure-File.txt, Meter).
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from custom_components.loxone import sensor as sensor_module
from custom_components.loxone.sensor import LoxoneMeterSensor


def _meter_config() -> dict:
    """A Meter whose negative-total format differs from the usual total format."""
    return {
        "controls": {
            "meter-uuid": {
                "name": "Stromzähler",
                "type": "Meter",
                "uuidAction": "meter-uuid",
                "room": "Technik",
                "cat": "Messung",
                "details": {
                    "type": "bidirectional",
                    "actualFormat": "%.0f",
                    "totalFormat": "%.2f",
                    "totalFormatNeg": "%.2f",
                    "storageFormat": "%.1f",
                },
                "states": {
                    "actual": "uuid-actual",
                    "total": "uuid-total",
                    "totalNeg": "uuid-totalneg",
                    "storage": "uuid-storage",
                },
            }
        }
    }


def _setup_meter_entities(loxconfig: dict) -> list:
    """Run the Meter part of async_setup_entry with a faked Miniserver."""
    miniserver = SimpleNamespace(
        lox_config=SimpleNamespace(json=loxconfig),
        serial="12345678",
        device_info={"identifiers": {("loxone", "12345678")}},
        listeners=[],
        async_signal_new_device=lambda new_type: "loxone-new-device",
    )
    hass = SimpleNamespace(data={})

    def fake_miniserver(hass, config_entry):
        return miniserver

    created: list = []

    original = sensor_module.get_miniserver_from_hass
    sensor_module.get_miniserver_from_hass = fake_miniserver
    try:
        asyncio.run(sensor_module.async_setup_entry(
            hass=hass, config_entry=SimpleNamespace(options={}),
            async_add_entities=lambda es, update_before_add=False: created.extend(es),
        ))
    finally:
        sensor_module.get_miniserver_from_hass = original
    return created


def _subsensors_by_suffix(entities) -> dict:
    return {
        e._attr_name.rsplit(" ", 1)[-1]: e for e in entities
    }


def test_meter_creates_one_subsensor_per_state():
    entities = _setup_meter_entities(_meter_config())
    meters = [e for e in entities if isinstance(e, LoxoneMeterSensor)]
    names = sorted(mock._attr_name for mock in meters)
    assert names == [
        "Stromzähler Actual",
        "Stromzähler Level",
        "Stromzähler Total",
        "Stromzähler Total Neg",
    ]


def test_meter_total_neg_uses_the_total_format_neg_detail():
    """Bug: 'Total Neg' was formatted with 'totalFormat' instead of
    'totalFormatNeg' - with a distinct negative format (e.g. a decimal
    separator flipped) the sub-sensor displayed the rounded positive format."""
    loxconfig = _meter_config()
    # make the two formats distinguishable:
    loxconfig["controls"]["meter-uuid"]["details"]["totalFormat"] = "%.0f"
    loxconfig["controls"]["meter-uuid"]["details"]["totalFormatNeg"] = "%.2f"

    entities = _subsensors_by_suffix(_setup_meter_entities(loxconfig))

    assert entities["Neg"]._format == "%.2f"


def test_meter_total_uses_the_total_format_detail():
    loxconfig = _meter_config()
    loxconfig["controls"]["meter-uuid"]["details"]["totalFormat"] = "%.0f"
    loxconfig["controls"]["meter-uuid"]["details"]["totalFormatNeg"] = "%.2f"

    entities = _subsensors_by_suffix(_setup_meter_entities(loxconfig))

    assert entities["Total"]._format == "%.0f"


def test_meter_actual_and_level_keep_their_own_formats():
    entities = _subsensors_by_suffix(_setup_meter_entities(_meter_config()))

    assert entities["Actual"]._format == "%.0f"
    assert entities["Level"]._format == "%.1f"


def test_meter_without_total_neg_state_creates_no_subsensor():
    loxconfig = _meter_config()
    del loxconfig["controls"]["meter-uuid"]["states"]["totalNeg"]

    entities = _subsensors_by_suffix(_setup_meter_entities(loxconfig))

    assert "Neg" not in entities


def test_meter_without_details_block_does_not_break_setup():
    """#614: a Meter without ``details`` must not fail the sensor platform."""
    loxconfig = _meter_config()
    del loxconfig["controls"]["meter-uuid"]["details"]

    entities = _setup_meter_entities(loxconfig)

    meters = [e for e in entities if isinstance(e, LoxoneMeterSensor)]
    assert len(meters) == 4
    assert all(e._format is None for e in meters)


def _storage_config(storage_format="%.1fkWh", storage_max=10) -> dict:
    loxconfig = _meter_config()
    details = loxconfig["controls"]["meter-uuid"]["details"]
    details.update({"type": "storage", "storageFormat": storage_format, "storageMax": storage_max})
    return loxconfig


def test_storage_level_is_a_measurement_not_a_total():
    """A battery's level goes up and down: energy storage, measurement (an
    energy total_increasing would read every discharge as a reset)."""
    from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass

    level = _subsensors_by_suffix(_setup_meter_entities(_storage_config()))["Level"]
    assert level.device_class == SensorDeviceClass.ENERGY_STORAGE
    assert level.state_class == SensorStateClass.MEASUREMENT


def test_storage_meter_gets_its_state_of_charge():
    from homeassistant.components.sensor import SensorDeviceClass

    from custom_components.loxone.sensor import LoxoneMeterChargeSensor

    entities = _setup_meter_entities(_storage_config())
    (charge,) = [e for e in entities if isinstance(e, LoxoneMeterChargeSensor)]
    assert charge.name == "Stromzähler State of charge"
    assert charge.device_class == SensorDeviceClass.BATTERY
    assert charge.native_unit_of_measurement == "%"
    assert charge.unique_id == "uuid-storage-charge"
    charge.async_schedule_update_ha_state = lambda *a: None
    asyncio.run(charge.event_handler(SimpleNamespace(data={"uuid-storage": 7.5})))
    assert charge.native_value == 75.0
    asyncio.run(charge.event_handler(SimpleNamespace(data={"uuid-storage": 12})))
    assert charge.native_value == 100.0


def test_water_tank_gets_a_fill_level_and_no_battery():
    from homeassistant.components.sensor import SensorDeviceClass

    from custom_components.loxone.sensor import LoxoneMeterChargeSensor

    entities = _setup_meter_entities(_storage_config("%.0fL", 3000))
    level = _subsensors_by_suffix(entities)["Level"]
    assert level.device_class == SensorDeviceClass.VOLUME_STORAGE
    (fill,) = [e for e in entities if isinstance(e, LoxoneMeterChargeSensor)]
    assert fill.name == "Stromzähler Fill level"
    assert fill.device_class is None


def test_storage_without_storage_max_gets_no_percentage():
    from custom_components.loxone.sensor import LoxoneMeterChargeSensor

    entities = _setup_meter_entities(_storage_config(storage_max=None))
    assert not [e for e in entities if isinstance(e, LoxoneMeterChargeSensor)]
