"""Central objects (buttons over selectedcontrols) against the structure file 17.3."""

import pytest

from homeassistant.const import Platform

from custom_components.loxone.controls.central_objects import COMMANDS
from tests.spec_helpers import build, make_control

MEMBERS = {"controls": [{"uuid": "a", "id": 1}, {"uuid": "b", "id": 4}]}


@pytest.mark.parametrize("control_type", sorted(COMMANDS))
async def test_every_command_goes_to_all_members(control_type):
    control = make_control(control_type, f"cc000000-0000-0000-ffff{len(control_type):012d}", [], details=MEMBERS)
    buttons = build(Platform.BUTTON, control)
    for button in buttons:
        await button.async_press()
    assert buttons.sent == [f"selectedcontrols/1,4/{cmd}" for cmd, _, _ in COMMANDS[control_type]]
    assert len({b.unique_id for b in buttons}) == len(buttons)


def test_no_members_no_buttons():
    control = make_control("CentralJalousie", "cc000000-0000-0000-ffff000000000099", [], details={"controls": []})
    assert build(Platform.BUTTON, control) == []


def test_jalousie_buttons_are_named_after_the_command():
    control = make_control("CentralJalousie", "cc000000-0000-0000-ffff000000000098", [], details=MEMBERS,
                           name="All blinds")
    names = {b.unique_id.rsplit("-", 1)[1]: b.name for b in build(Platform.BUTTON, control)}
    assert names["fullup"] == "All blinds Up"
    assert names["noauto"] == "All blinds Automatic off"


def test_all_central_types_of_the_structure_file_are_covered():
    assert set(COMMANDS) == {"CentralAlarm", "CentralAudioZone", "CentralGate", "CentralJalousie", "CentralWindow"}


@pytest.mark.parametrize(("control_type", "command"), [
    ("CentralAlarm", "on"), ("CentralAudioZone", "pause"), ("CentralGate", "open"), ("CentralWindow", "fullopen"),
])
async def test_central_type_sends_its_command_to_the_members(control_type, command):
    control = make_control(control_type, "cc000000-0000-0000-ffff000000000077", [], details=MEMBERS)
    built = build(Platform.BUTTON, control)
    await built.by_key()[command].async_press()
    assert built.sent == [f"selectedcontrols/1,4/{command}"]
