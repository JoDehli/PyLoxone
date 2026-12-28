"""Miniserver settings (jdev/cfg/ntp, timezoneoffset, updatelevel) as diagnostic sensors."""

import json
import re
from unittest.mock import AsyncMock

from pyloxone_api.exceptions import LoxoneCommandError

from custom_components.loxone import miniserver_config
from custom_components.loxone.operating_mode_schedule import _reply_matcher

VALUES = {"ntp": "pool.ntp.org", "timezoneoffset": "60", "updatelevel": "Release"}


def _reply(command, matcher, timeout):
    name = command.split("/")[2]
    return json.dumps({"LL": {"control": f"dev/cfg/{name}", "value": VALUES[name], "Code": "200"}})


async def _sensors(hass, monkeypatch, mock_entry, setup_loxone_entry, reply=_reply):
    from pyloxone_api.connection import LoxoneConnection

    monkeypatch.setattr(LoxoneConnection, "_request_bare_reply", AsyncMock(side_effect=reply), raising=True)
    await setup_loxone_entry(mock_entry)
    sensors = {e._key: e for e in hass.data["entity_components"]["sensor"].entities
               if isinstance(e, miniserver_config.MiniserverConfigSensor)}
    await sensors["ntp"].coordinator.async_refresh()
    await hass.async_block_till_done()
    return sensors


async def test_settings(hass, monkeypatch, mock_connection, mock_entry, setup_loxone_entry):
    sensors = await _sensors(hass, monkeypatch, mock_entry, setup_loxone_entry)
    assert {key: hass.states.get(s.entity_id).state for key, s in sensors.items()} == {
        "ntp": "pool.ntp.org", "timezone_offset": "60", "update_level": "Release"}


async def test_refused_setting_is_unknown(hass, monkeypatch, mock_connection, mock_entry, setup_loxone_entry):
    def reply(command, matcher, timeout):
        if "updatelevel" in command:
            raise LoxoneCommandError(403, "no")
        return _reply(command, matcher, timeout)

    sensors = await _sensors(hass, monkeypatch, mock_entry, setup_loxone_entry, reply)
    assert hass.states.get(sensors["update_level"].entity_id).state == "unknown"
    assert hass.states.get(sensors["ntp"].entity_id).state == "pool.ntp.org"


def test_reply_matcher_takes_cfg_and_sps():
    assert _reply_matcher("jdev/cfg/ntp").match('{"LL": {"control": "dev/cfg/ntp", "value": "x"}}')
    assert _reply_matcher("jdev/sps/calendargetentries").match('{"LL": {"control": "jdev/sps/calendargetentries"}}')
    assert not _reply_matcher("jdev/cfg/ntp").match('{"LL": {"control": "dev/sps/ntp"}}')
    assert isinstance(_reply_matcher("jdev/cfg/ntp"), re.Pattern)
