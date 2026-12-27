"""Heating and cooling period binary sensors."""

import datetime as dt
import json
from unittest.mock import AsyncMock, patch

from custom_components.loxone import heating_period

PERIODS = {"calendargetheatperiod": "10-15/04-15", "calendargetcoolperiod": "06-01/08-31"}


def _reply(command, matcher, timeout):
    name = command.split("/")[2]
    return json.dumps({"LL": {"control": f"dev/sps/{name}", "value": PERIODS.get(name, ""), "Code": "200"}})


async def _sensors(hass, monkeypatch, mock_entry, setup_loxone_entry, reply=_reply):
    from pyloxone_api.connection import LoxoneConnection

    monkeypatch.setattr(LoxoneConnection, "_request_bare_reply", AsyncMock(side_effect=reply), raising=True)
    await setup_loxone_entry(mock_entry)
    sensors = {e._key: e for e in hass.data["entity_components"]["binary_sensor"].entities
               if isinstance(e, heating_period.LoxonePeriodSensor)}
    await sensors["heating_period"].coordinator.async_refresh()
    await hass.async_block_till_done()
    return sensors


async def test_period_sensors(hass, monkeypatch, mock_connection, mock_entry, setup_loxone_entry):
    sensors = await _sensors(hass, monkeypatch, mock_entry, setup_loxone_entry)
    heat, cool = sensors["heating_period"], sensors["cooling_period"]
    assert heat.extra_state_attributes == {"start": "10-15", "end": "04-15"}
    assert cool.extra_state_attributes == {"start": "06-01", "end": "08-31"}
    winter = dt.datetime(2026, 12, 25, 12, tzinfo=dt.UTC)
    with patch.object(heating_period.dt_util, "now", return_value=winter):
        assert heat.is_on is True and cool.is_on is False
    with patch.object(heating_period.dt_util, "now", return_value=winter.replace(month=7)):
        assert heat.is_on is False and cool.is_on is True
    state = hass.states.get(heat.entity_id)
    assert state.attributes["friendly_name"].endswith("Heating period")
    assert heat.unique_id == "TEST-SERIAL-0001-heating-period"


async def test_without_period(hass, monkeypatch, mock_connection, mock_entry, setup_loxone_entry):
    def refused(command, matcher, timeout):
        name = command.split("/")[2]
        return json.dumps({"LL": {"control": f"dev/sps/{name}", "value": "", "Code": "404"}})

    sensors = await _sensors(hass, monkeypatch, mock_entry, setup_loxone_entry, refused)
    assert sensors["heating_period"].is_on is False
    assert sensors["heating_period"].extra_state_attributes == {"start": None, "end": None}
