"""CentralAlarm: one alarm panel for all burglar alarms of the central object."""

import asyncio
import json
from unittest.mock import MagicMock

import pytest
from homeassistant.components.alarm_control_panel import AlarmControlPanelEntityFeature, AlarmControlPanelState
from homeassistant.const import Platform
from homeassistant.exceptions import ServiceValidationError

from custom_components.loxone.const import SECUREDSENDDOMAIN, SENDDOMAIN
from custom_components.loxone.controls import SetupContext, build_control_entities

STATES = ("armed", "disabledMove", "level", "nextLevel", "armedDelay", "armedAt")
S = AlarmControlPanelState


def _alarm(*, ids=(1, 2), secured=(), known=("a", "b")):
    controls = {
        name: {
            "type": "Alarm",
            "uuidAction": name,
            "name": name.upper(),
            "isSecured": name in secured,
            "states": {state: f"{state}-{name}" for state in STATES},
        }
        for name in known
    }
    controls["central"] = {
        "type": "CentralAlarm",
        "uuidAction": "central",
        "name": "All",
        "room": "",
        "cat": "",
        "isSecured": "central" in secured,
        "details": {"controls": [{"uuid": u, "id": i} for u, i in zip(("a", "b"), ids, strict=True)]},
    }
    ctx = SetupContext(
        hass=None,
        config_entry=None,
        miniserver=None,
        loxconfig={"rooms": {}, "cats": {}, "controls": {"central": controls.pop("central")}},
        async_add_entities=None,
    )
    # The members are added afterwards, so that only the central object is built.
    ctx.loxconfig["controls"].update({k: {**v, "type": "Member"} for k, v in controls.items()})
    entities = build_control_entities(Platform.ALARM_CONTROL_PANEL, ctx)
    for entity in entities:
        entity.hass = MagicMock()
        entity.entity_id = "alarm_control_panel.all"
        entity.async_schedule_update_ha_state = MagicMock()
    return entities


def _receive(alarm, **data):
    asyncio.run(alarm.event_handler(MagicMock(data={k.replace("_", "-"): v for k, v in data.items()})))


@pytest.mark.parametrize(
    ("method", "args", "command"),
    [
        ("async_alarm_arm_away", (), "delayedon"),
        ("async_alarm_disarm", (), "off"),
        ("async_acknowledge", (), "quit"),
        ("async_arm_now", (True,), "on"),
    ],
)
def test_commands_address_all_members(method, args, command):
    (alarm,) = _alarm()
    asyncio.run(getattr(alarm, method)(*args))
    alarm.hass.bus.async_fire.assert_called_once_with(
        SENDDOMAIN, {"uuid": "central", "value": f"selectedcontrols/1,2/{command}"}
    )


@pytest.mark.parametrize("secured", ["a", "central"])
def test_visualization_password(secured):
    (alarm,) = _alarm(secured=(secured,))
    assert alarm.code_format is not None
    with pytest.raises(ServiceValidationError):
        asyncio.run(alarm.async_alarm_disarm())
    alarm.hass.bus.async_fire.assert_not_called()
    asyncio.run(alarm.async_alarm_disarm("1234"))
    alarm.hass.bus.async_fire.assert_called_once_with(
        SECUREDSENDDOMAIN, {"uuid": "central", "value": "selectedcontrols/1,2/off", "code": "1234"}
    )


def test_no_code_without_password():
    (alarm,) = _alarm()
    assert alarm.code_format is None
    assert alarm.code_arm_required is False
    assert alarm.supported_features == AlarmControlPanelEntityFeature.ARM_AWAY


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"armed_a": 0}, None),  # the other one has not reported yet
        ({"armed_a": 0, "armed_b": 0}, S.DISARMED),
        ({"armed_a": 1, "armed_b": 1}, S.ARMED_AWAY),
        ({"armed_a": 1, "armed_b": 0}, S.ARMED_CUSTOM_BYPASS),
        ({"armed_a": 1, "armed_b": 1, "disabledMove_a": 1, "disabledMove_b": 1}, S.ARMED_HOME),
        ({"armed_a": 1, "armed_b": 1, "disabledMove_a": 1}, S.ARMED_HOME),
        ({"armed_a": 0, "armed_b": 0, "armedDelay_b": 20}, S.ARMING),
        ({"armed_a": 1, "armed_b": 0, "nextLevel_a": 1}, S.PENDING),
        ({"armed_a": 1, "armed_b": 0, "level_a": 1}, S.TRIGGERED),
        ({"armed_a": 1, "level_a": 1}, S.TRIGGERED),  # an alarm does not wait for the others
    ],
)
def test_state_follows_the_members(data, expected):
    (alarm,) = _alarm()
    assert alarm.alarm_state is None
    _receive(alarm, **data)
    assert alarm.alarm_state == expected


def test_a_member_the_user_may_not_see_is_ignored():
    (alarm,) = _alarm(known=("a",))
    _receive(alarm, armed_a=1)
    assert alarm.alarm_state == S.ARMED_AWAY


def test_motion_detection_is_refused():
    """The central object has no command for it, so nothing may be sent."""
    (alarm,) = _alarm()
    for call in (alarm.async_arm_now(False), alarm.async_set_motion_detection(True)):
        with pytest.raises(ServiceValidationError):
            asyncio.run(call)
    alarm.hass.bus.async_fire.assert_not_called()


def test_only_changes_write_the_state():
    (alarm,) = _alarm()
    _receive(alarm, other=1)
    _receive(alarm, armed_a=1)
    _receive(alarm, armed_a=1)
    alarm.async_schedule_update_ha_state.assert_called_once()


def test_members_attribute_is_translated():
    (alarm,) = _alarm()
    _receive(alarm, armed_a=1)
    attributes = alarm.extra_state_attributes
    assert attributes["members"] == [
        {"uuid": "a", "name": "A", "state": S.ARMED_AWAY},
        {"uuid": "b", "name": "B", "state": None},
    ]
    with open("custom_components/loxone/translations/en.json") as file:
        texts = json.load(file)["entity"]["alarm_control_panel"]["central_alarm"]["state_attributes"]
    assert attributes.keys() - {"device_type", "platform", "uuid"} <= texts.keys()


def test_no_entity_without_member_ids():
    assert _alarm(ids=(None, None)) == []
