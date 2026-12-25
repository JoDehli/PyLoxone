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
    assert sensors["mode"].native_value == "Tuesday"  # modes 3-9 are the weekdays
    assert sensors["mode"].extra_state_attributes["mode_id"] == 4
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
    assert main.entity_registry_enabled_default is True  # the current value is shown
    assert field(main.device_info, "model") == "IRCV2Daytimer"
    assert field(main.device_info, "via_device") == (DOMAIN, IRC)
    assert main.name == "Office Heating and Cooling"


import pytest  # noqa: E402
from tests.device_info import field


@pytest.mark.parametrize(("daytimer_type", "parent_type"), [
    ("IRCDaytimer", "IRoomController"),
    ("IRCV2Daytimer", "IRoomControllerV2"),
    ("PoolDaytimer", "PoolController"),
])
def test_daytimer_sub_controls_get_their_own_type_below_the_parent(daytimer_type, parent_type):
    parent_uuid = f"dd000000-0000-0000-ffff{len(daytimer_type):010d}aa"
    sub = {"name": "Schedule", "type": daytimer_type, "uuidAction": f"{parent_uuid}/timer",
           "details": {"analog": True, "format": "%.1f"}, "states": {"value": "s-value", "mode": "s-mode"}}
    parent = make_control(parent_type, parent_uuid, [], name="Parent", subControls={sub["uuidAction"]: sub})
    sensors = build(Platform.SENSOR, parent).by_key()
    main = sensors[""]
    assert field(main.device_info, "model") == daytimer_type
    assert field(main.device_info, "via_device") == (DOMAIN, parent_uuid)
    assert main.entity_registry_enabled_default is True  # the current value is shown


@pytest.mark.parametrize(("raw", "text", "attributes"), [
    (57648.0, "22.5 °C (heating)", {"temperature": 22.5, "heating": True, "cooling": False}),
    (0x4E50, "7.8 °C (cooling)", {"temperature": 7.8, "heating": False, "cooling": True}),
    (0xE170, "22.5 °C (heating and cooling)", {"temperature": 22.5, "heating": True, "cooling": True}),
    (0xFFCE30, "-5 °C (heating)", {"temperature": -5.0, "heating": True, "cooling": False}),
    (1, "Comfort temperature", {"mode": "Comfort temperature"}),
    (2, "Building protection", {"mode": "Building protection"}),
])
async def test_ircv2_daytimer_value_is_decoded(raw, text, attributes):
    """Structure file 17.3, "Manual Temperature Range in Schedule" (57648 = 22.5 °C, heating only)."""
    sub = {"name": "Heating and Cooling", "type": "IRCV2Daytimer", "uuidAction": f"{IRC}/daytimer",
           "details": {"analog": True, "format": "%.1f °"}, "states": {"value": "s-value"}}
    parent = make_control("IRoomControllerV2", IRC, ["tempActual"], name="Office",
                          subControls={sub["uuidAction"]: sub})
    sensors = build(Platform.SENSOR, parent).by_key()
    value = sensors[""]
    await push([value], value=raw)
    assert value.native_value == text
    assert value.native_unit_of_measurement is None
    assert {k: v for k, v in value.extra_state_attributes.items() if k in attributes} == attributes
    assert value.entity_registry_enabled_default is True


async def test_ircdaytimer_value_is_the_temperature_id():
    sub = {"name": "Schedule", "type": "IRCDaytimer", "uuidAction": f"{IRC}/irc1",
           "details": {"analog": True}, "states": {"value": "s-value"}}
    parent = make_control("IRoomController", IRC, ["tempActual"], name="Office", subControls={sub["uuidAction"]: sub})
    value = build(Platform.SENSOR, parent).by_key()[""]
    await push([value], value=5)
    assert value.native_value == "Increased heat"
