"""The activity log of presence detectors and alarms, from their ``Tracker`` sub-control."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from custom_components.loxone import _async_handle_get_control_history
from custom_components.loxone.const import DOMAIN
from custom_components.loxone.coordinator import LoxoneCoordinator
from custom_components.loxone.tracker import (alarm_triggers, miniserver_time_zone,
                                              parse_alarm_start,
                                              parse_tracker_entries,
                                              presence_log_state_uuids)

VIENNA = dt_util.get_time_zone("Europe/Vienna")

# The form a Miniserver (17.3) sends, with other names and times.
RAW = (
    "2026-01-15 07:30:10 Presence detected\x14Motion sensor hall"
    "|2026-01-15 07:45:12 Presence ended\x14Last presence: Motion sensor hall"
    "|2026-01-15 08:02:41 Presence detected\x1424 Motion sensor stairs (Tree)"
    "|2026-01-15 08:02:41 Presence detected\x14Motion sensor hall"
)
EXPECTED = [
    {"ts": 1768458610, "what": "Presence detected\nMotion sensor hall"},
    {"ts": 1768459512, "what": "Presence ended\nLast presence: Motion sensor hall"},
    # Two sensors in the same second keep their order.
    {"ts": 1768460561, "what": "Presence detected\n24 Motion sensor stairs (Tree)"},
    {"ts": 1768460561, "what": "Presence detected\nMotion sensor hall"},
]


def _tracker(state: str) -> dict:
    return {"type": "Tracker", "details": {"maxEntries": 50}, "states": {"entries": state}}


STRUCTURE = {
    "globalStates": {"miniserverTime": "u-time", "sunrise": "u-sunrise"},
    "controls": {
        "presence": {"type": "PresenceDetector", "subControls": {"presence/tracker": _tracker("u-entries")}},
        "old-presence": {"type": "PresenceDetector", "details": {}},
        "alarm": {"type": "Alarm", "subControls": {"alarm/sensors": _tracker("u-alarm")}},
        "smoke": {"type": "SmokeAlarm", "subControls": {"smoke/sensors": _tracker("u-smoke")}},
        "code-touch": {"type": "NfcCodeTouch", "subControls": {"code-touch/log": _tracker("u-code-touch")}},
        "fan": {
            "type": "Ventilation",
            "subControls": {
                "fan/presence": {"type": "PresenceDetector", "subControls": {"t": _tracker("u-nested")}}
            },
        },
    }
}


@pytest.fixture(autouse=True)
def _time_zone():
    before = dt_util.get_default_time_zone()
    dt_util.set_default_time_zone(VIENNA)
    yield
    dt_util.set_default_time_zone(before)


def _setup():
    coordinator = LoxoneCoordinator.__new__(LoxoneCoordinator)
    history = AsyncMock()
    coordinator.api = SimpleNamespace(get_control_history=history, structure_file=STRUCTURE)
    coordinator._control_uuids = frozenset({"presence", "old-presence", "alarm", "smoke", "code-touch", "fan", "fan/presence"})
    coordinator._presence_log_uuids = presence_log_state_uuids(STRUCTURE)
    coordinator.presence_log_states = {}
    return SimpleNamespace(data={DOMAIN: {"a": coordinator}}), coordinator, history


async def _log(hass, uuid: str) -> list:
    response = await _async_handle_get_control_history(hass, SimpleNamespace(data={"uuid": uuid}))
    return response["entries"]


def test_entries_are_read_as_local_time():
    assert parse_tracker_entries(RAW, VIENNA) == EXPECTED


def test_summer_time():
    assert parse_tracker_entries("2026-07-15 07:30:10 A", VIENNA) == [{"ts": 1784093410, "what": "A"}]


def test_entries_are_sorted_oldest_first():
    first, second, *_ = RAW.split("|")
    assert parse_tracker_entries(f"{second}|{first}", VIENNA) == EXPECTED[:2]


def test_fractions_are_dropped_after_sorting():
    raw = "2026-01-15 07:30:10.900 Later|2026-01-15 07:30:10.100 Earlier"
    assert parse_tracker_entries(raw, VIENNA) == [
        {"ts": 1768458610, "what": "Earlier"},
        {"ts": 1768458610, "what": "Later"},
    ]


@pytest.mark.parametrize("raw", ["", 0.0, None, "|", "no time here", "2026-13-45 07:30:10 Text"])
def test_what_is_not_an_entry_is_left_out(raw):
    assert parse_tracker_entries(raw, VIENNA) == []


def test_only_trackers_of_presence_detectors_and_alarms():
    assert presence_log_state_uuids(STRUCTURE) == {"u-entries", "u-alarm", "u-smoke", "u-nested", "u-time"}
    assert presence_log_state_uuids(None) == frozenset()


@pytest.mark.parametrize(("uuid", "state"), [("presence", "u-entries"), ("fan/presence", "u-nested"), ("alarm", "u-alarm"), ("smoke", "u-smoke")])
async def test_action_returns_the_log_without_a_request(uuid, state):
    hass, coordinator, history = _setup()
    coordinator.update_presence_log_states({state: RAW, "u-code-touch": RAW, "u-other": 1.0})
    assert await _log(hass, uuid) == EXPECTED
    assert set(coordinator.presence_log_states) == {state}
    history.assert_not_awaited()


async def test_times_are_those_of_the_miniserver():
    """Home Assistant in UTC, the Miniserver an hour ahead."""
    dt_util.set_default_time_zone(dt_util.UTC)
    hass, coordinator, _ = _setup()
    coordinator.update_presence_log_states({"u-entries": RAW, "u-time": "2026-01-15 08:00:00 +01:00:00"})
    assert await _log(hass, "presence") == EXPECTED


@pytest.mark.parametrize("raw", ["2026-01-15 08:00:00 +01:00:00", "2026-07-15 08:00:00 +02:00:00", None, 0.0, "soon", "2026-01-15 08:00:00 x"])
def test_time_zone_of_home_assistant_if_it_fits_or_nothing_is_known(raw):
    assert miniserver_time_zone(raw) is VIENNA


def test_time_zone_from_the_offset():
    zone = miniserver_time_zone("2026-01-15 08:00:00 -05:00:00")
    assert zone.utcoffset(None).total_seconds() == -5 * 3600


async def test_an_empty_log():
    hass, coordinator, _ = _setup()
    coordinator.update_presence_log_states({"u-entries": ""})
    assert await _log(hass, "presence") == []


async def test_error_before_the_log_arrived():
    hass, _, _ = _setup()
    with pytest.raises(HomeAssistantError):
        await _log(hass, "presence")


async def test_presence_detector_without_tracker_has_no_log():
    hass, _, history = _setup()
    assert await _log(hass, "old-presence") == []
    history.assert_not_awaited()


ALARM_LOG = "2026-01-15 07:00:00 Old|2026-01-15 07:30:10.5 Door|2026-01-15 07:31:00 Window|2026-01-15 07:32:00 Cellar"


@pytest.mark.parametrize(
    ("started", "triggers"),
    [
        ("2026-01-15 07:30:10", ["Window", "Cellar"]),
        ("2026-01-15 07:32:00", ["Cellar"]),
        ("2026-01-15 08:00:00", []),
        ("", []),
        (0.0, []),
        (None, []),
    ],
)
def test_triggers_since_the_start_of_the_alarm(started, triggers):
    assert alarm_triggers(ALARM_LOG, parse_alarm_start(started)) == triggers
