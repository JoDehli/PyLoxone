"""Tests for Loxone sensor matching and device class detection."""
import pytest

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    LIGHT_LUX,
    PERCENTAGE,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfRatio,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfVolume,
    UnitOfVolumeFlowRate,
)

from custom_components.loxone.sensor import (
    SENSOR_TYPES,
    UNAMBIGUOUS_UNITS,
    match_sensor_description,
)
from custom_components.loxone.helpers import clean_unit


# Every unit that decides the device class on its own.
UNITS = [
    (UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    (UnitOfTemperature.FAHRENHEIT, SensorDeviceClass.TEMPERATURE),
    (LIGHT_LUX, SensorDeviceClass.ILLUMINANCE),
    ("Lx", SensorDeviceClass.ILLUMINANCE),  # Loxone sometimes sends Lx instead of lx
    ("lux", SensorDeviceClass.ILLUMINANCE),
    (UnitOfRatio.PARTS_PER_MILLION, SensorDeviceClass.CO2),
    (UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY),
    (UnitOfEnergy.WATT_HOUR, SensorDeviceClass.ENERGY),
    (UnitOfEnergy.MEGA_WATT_HOUR, SensorDeviceClass.ENERGY),
    (UnitOfPower.WATT, SensorDeviceClass.POWER),
    (UnitOfPower.KILO_WATT, SensorDeviceClass.POWER),
    (UnitOfVolumeFlowRate.LITERS_PER_HOUR, SensorDeviceClass.VOLUME_FLOW_RATE),
    (UnitOfVolumeFlowRate.LITERS_PER_MINUTE, SensorDeviceClass.VOLUME_FLOW_RATE),
    (UnitOfVolume.LITERS, SensorDeviceClass.WATER),
    (UnitOfSpeed.KILOMETERS_PER_HOUR, SensorDeviceClass.WIND_SPEED),
]


@pytest.mark.parametrize(("unit", "device_class"), UNITS)
def test_unit_decides_the_device_class(unit, device_class):
    desc = match_sensor_description(unit=unit)
    assert desc is not None
    assert desc.device_class == device_class
    # All units of a device class share one description.
    assert desc is next(d for d in SENSOR_TYPES if d.device_class == device_class)
    assert unit in UNAMBIGUOUS_UNITS


@pytest.mark.parametrize(
    ("unit", "state_class"),
    [
        (UnitOfEnergy.KILO_WATT_HOUR, SensorStateClass.TOTAL_INCREASING),
        (UnitOfVolume.LITERS, SensorStateClass.TOTAL_INCREASING),
        (UnitOfVolumeFlowRate.LITERS_PER_HOUR, SensorStateClass.MEASUREMENT),
    ],
)
def test_state_class(unit, state_class):
    assert match_sensor_description(unit=unit).state_class == state_class


@pytest.mark.parametrize(
    ("name", "category", "device_class"),
    [
        ("Sensor", "Vlhkost", SensorDeviceClass.HUMIDITY),
        ("Sensor", "Humidity", SensorDeviceClass.HUMIDITY),
        ("Sensor", "Feuchtigkeit", SensorDeviceClass.HUMIDITY),
        ("Vlhkost Ložnice", "", SensorDeviceClass.HUMIDITY),
        ("NUKI Battery", "", SensorDeviceClass.BATTERY),
        ("Akku Level", "", SensorDeviceClass.BATTERY),
    ],
)
def test_percentage_is_decided_by_name_or_category(name, category, device_class):
    desc = match_sensor_description(unit=PERCENTAGE, name=name, category=category)
    assert desc is not None
    assert desc.device_class == device_class


@pytest.mark.parametrize(
    "kwargs",
    [
        {"unit": "foo"},
        {"unit": UnitOfVolume.CUBIC_METERS},  # water, gas or air
        {"unit": PERCENTAGE, "name": "Random", "category": "Unknown"},
    ],
)
def test_no_match(kwargs):
    assert match_sensor_description(**kwargs) is None


def test_percentage_is_ambiguous():
    """It could be humidity or battery."""
    assert PERCENTAGE not in UNAMBIGUOUS_UNITS


@pytest.mark.parametrize(
    ("format_string", "unit"),
    [
        ("%.1f %%", PERCENTAGE),
        ("%.1f °C", UnitOfTemperature.CELSIUS),
        ("%.2f kWh", UnitOfEnergy.KILO_WATT_HOUR),
        ("%.1f K", "K"),
        ("%.0f lux", "lux"),
        ("%.0f Lx", "Lx"),
        ("%.0f ppm", UnitOfRatio.PARTS_PER_MILLION),
        ("%.1f", ""),
        ("%.3f L/h", UnitOfVolumeFlowRate.LITERS_PER_HOUR),
        ("%.1fL", UnitOfVolume.LITERS),  # totalFormat often omits the space
    ],
)
def test_unit_of_a_format_string(format_string, unit):
    assert clean_unit(format_string) == unit


# ============================================================================
# Tests: SENSOR_TYPES structure
# ============================================================================


class TestSensorTypesStructure:
    """Test that SENSOR_TYPES are well-formed classification objects."""

    def test_every_description_has_device_class(self):
        """No description should be missing a device_class (unlike the old humidity_or_battery)."""
        for desc in SENSOR_TYPES:
            assert desc.device_class is not None, f"{desc.key} has no device_class"

    def test_every_description_has_state_class(self):
        for desc in SENSOR_TYPES:
            assert desc.state_class is not None, f"{desc.key} has no state_class"

    def test_no_native_unit_in_descriptions(self):
        """Descriptions are classification-only; unit comes from _attr_* in __init__."""
        for desc in SENSOR_TYPES:
            assert desc.native_unit_of_measurement is None, (
                f"{desc.key} should not set native_unit_of_measurement"
            )

    def test_ten_descriptions(self):
        """One per concept: temp, wind, energy, power, volume_flow_rate, water, illuminance, co2, humidity, battery."""
        assert len(SENSOR_TYPES) == 10

    def test_unique_keys(self):
        keys = [desc.key for desc in SENSOR_TYPES]
        assert len(keys) == len(set(keys))
