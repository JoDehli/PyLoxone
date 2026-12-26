"""NfcCodeTouch against the structure file 17.3."""

import datetime

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "nn000000-0000-0000-ffff000000000001"
STATES = ["historyDate", "codeDate", "deviceState", "keyPadAuthType"]
OUTPUTS = {"accessOutputs": {"q1": "Front door", "q3": "Garage"}}


async def test_states():
    control = make_control("NfcCodeTouch", UUID, STATES, details=OUTPUTS)
    sensors = build(Platform.SENSOR, control).by_key()
    binary = build(Platform.BINARY_SENSOR, control).by_key()
    await push([*sensors.values(), *binary.values()], historyDate=1700000000000, codeDate=0, deviceState=4,
               keyPadAuthType=1)
    assert sensors["last-access"].native_value == datetime.datetime.fromtimestamp(1700000000, datetime.UTC)
    assert sensors["codes-changed"].native_value is None
    assert sensors["auth-type"].native_value == "code_or_nfc"
    assert binary["online"].is_on is True
    assert binary["nfc-available"].is_on is False


async def test_output_buttons():
    buttons = build(Platform.BUTTON, make_control("NfcCodeTouch", UUID, STATES, details=OUTPUTS, isSecured=False))
    assert [b.name for b in buttons] == ["NfcCodeTouch Front door", "NfcCodeTouch Garage"]
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["output/1", "output/3"]


def test_secured_block_gets_no_output_buttons():
    control = make_control("NfcCodeTouch", UUID, STATES, details=OUTPUTS, isSecured=True)
    assert build(Platform.BUTTON, control) == []
