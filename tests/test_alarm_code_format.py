"""Secured Loxone alarms take the visualisation password, which may contain
letters - the HA alarm card must not show a numeric-only keypad."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from homeassistant.components.alarm_control_panel.const import (
    AlarmControlPanelEntityFeature,
    CodeFormat,
)

from custom_components.loxone.alarm_control_panel import LoxoneAlarm
from custom_components.loxone.const import SECUREDSENDDOMAIN, SENDDOMAIN


def _alarm(is_secured: bool) -> LoxoneAlarm:
    return LoxoneAlarm(
        name="Alarm",
        uuidAction="alarm-uuid",
        room="",
        cat="",
        type="Alarm",
        isSecured=is_secured,
        states={},
        details={},
    )


def test_secured_alarm_accepts_text_codes():
    alarm = _alarm(True)
    assert alarm._attr_code_arm_required is True
    assert alarm._attr_code_format == CodeFormat.TEXT


def test_unsecured_alarm_needs_no_code():
    alarm = _alarm(False)
    assert alarm._attr_code_arm_required is False
    assert alarm._attr_code_format is None


# ---------------------------------------------------------------------------
# Night / vacation arming (#323)
# ---------------------------------------------------------------------------


def test_alarm_supports_night_and_vacation():
    features = _alarm(False).supported_features
    for feature in (
        AlarmControlPanelEntityFeature.ARM_HOME,
        AlarmControlPanelEntityFeature.ARM_AWAY,
        AlarmControlPanelEntityFeature.ARM_NIGHT,
        AlarmControlPanelEntityFeature.ARM_VACATION,
    ):
        assert features & feature


@pytest.mark.parametrize(
    ("method", "value"),
    [
        ("async_alarm_arm_home", "delayedon/0"),
        ("async_alarm_arm_night", "delayedon/0"),
        ("async_alarm_arm_away", "delayedon/1"),
        ("async_alarm_arm_vacation", "delayedon/1"),
    ],
)
@pytest.mark.parametrize("is_secured", [False, True])
async def test_alarm_arm_sends_command(method, value, is_secured):
    alarm = _alarm(is_secured)
    alarm.hass = MagicMock()
    alarm.async_schedule_update_ha_state = MagicMock()

    await getattr(alarm, method)(code="1234")

    if is_secured:
        alarm.hass.bus.async_fire.assert_called_once_with(
            SECUREDSENDDOMAIN, {"uuid": "alarm-uuid", "value": value, "code": "1234"}
        )
    else:
        alarm.hass.bus.async_fire.assert_called_once_with(SENDDOMAIN, {"uuid": "alarm-uuid", "value": value})
