"""Daytimer and its room/pool controller variants against the structure file 17.3."""

from homeassistant.const import Platform

from custom_components.loxone.const import DOMAIN
from tests.spec_helpers import build, make_control, push

UUID = "dd000000-0000-0000-ffff000000000001"
IRC = "dd000000-0000-0000-ffff000000000002"


async def test_analog_daytimer():
    control = make_control("Daytimer", UUID, ["value", "mode", "override", "needsActivation"],
                           details={"analog": True, "format": "%.1f°C"}, name="Heating schedule")
    sensors = build(Platform.SENSOR, control).by_key()
    await push(list(sensors.values()), value=21.5, mode=4, override=120)
    assert sensors[""].native_value == 21.5
    assert sensors[""].native_unit_of_measurement == "°C"
    assert sensors["mode"].native_value == 4
    assert sensors["override"].native_value == 120
    assert sensors[""].entity_registry_enabled_default is True
    buttons = build(Platform.BUTTON, control)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["pulse", "stopOverride"]


async def test_digital_daytimer_is_a_binary_sensor():
    control = make_control("Daytimer", UUID, ["value"], details={"analog": False})
    assert "" not in build(Platform.SENSOR, control).by_key()
    (binary,) = build(Platform.BINARY_SENSOR, control)
    await push([binary], value=1)
    assert binary.is_on is True
    assert build(Platform.BUTTON, control) == []


def test_room_controller_daytimer_is_a_disabled_sub_device():
    sub = {"name": "Heating and Cooling", "type": "IRCV2Daytimer", "uuidAction": f"{IRC}/daytimer",
           "details": {"analog": True, "format": "%.1f °"}, "states": {"value": "s-value", "mode": "s-mode"}}
    parent = make_control("IRoomControllerV2", IRC, ["tempActual"], name="Office",
                          subControls={sub["uuidAction"]: sub})
    sensors = build(Platform.SENSOR, parent).by_key()
    main = sensors[""]
    assert main.unique_id == f"{IRC}/daytimer"
    assert main.entity_registry_enabled_default is False
    assert main.device_info["model"] == "IRCV2Daytimer"
    assert main.device_info["via_device"] == (DOMAIN, IRC)
    assert main.name == "Office Heating and Cooling"
