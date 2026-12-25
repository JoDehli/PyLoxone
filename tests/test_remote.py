"""Remote (media controller) against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "rr000000-0000-0000-ffff000000000001"
CONTROL = make_control("Remote", UUID, ["mode", "active", "timeout"], name="TV",
                       details={"modeList": {"1": {"name": "Watch TV", "usedButtons": []}, "2": {"name": "Radio"}}})


async def test_modes_as_activities():
    remotes = build(Platform.REMOTE, CONTROL)
    (remote,) = remotes
    assert remote.activity_list == ["Watch TV", "Radio"]
    await push([remote], mode=2, active=1)
    assert remote.is_on is True
    assert remote.current_activity == "Radio"
    await push([remote], mode=0)
    assert remote.is_on is False and remote.current_activity is None
    await remote.async_turn_on(activity="Watch TV")
    await remote.async_turn_on()
    await remote.async_turn_off()
    assert remotes.sent == ["mode/1", "on", "reset"]


async def test_send_command_presses_and_releases():
    remotes = build(Platform.REMOTE, CONTROL)
    await remotes[0].async_send_command(["play", "volplus", "num4"], num_repeats=2)
    assert remotes.sent == ["play", "volplus", "volplusoff", "num4"] * 2
