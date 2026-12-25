"""MailBox (parcel safe) against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "mm000000-0000-0000-ffff000000000001"
CONTROL = make_control("MailBox", UUID, ["notificationsDisabledInput", "packetReceived", "mailReceived",
                                         "disableEndTime"], name="Parcel safe")


async def test_states_and_buttons():
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    await push([*binary.values(), *sensors.values()], packetReceived=1, mailReceived=0, disableEndTime=0)
    assert binary["packet"].is_on is True
    assert binary["mail"].is_on is False
    assert sensors["disable-end-time"].native_value is None
    buttons = build(Platform.BUTTON, CONTROL)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == ["confirmPacket", "confirmMail", "disableNotifications/0"]
