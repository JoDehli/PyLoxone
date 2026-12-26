"""The integration over a structure file in the shapes a real Miniserver sends.

``fixtures/LoxAPP3_real_shapes.json`` is one control of each type from a
real LoxAPP3.json (Miniserver 17.x), anonymised: uuids, serial numbers,
addresses and every name are replaced; states, details and their values are
as the Miniserver sent them. The synthetic harness fixture misses many of
these (``details.modes`` of a Wallbox2, ``mediaServer`` with ``subType`` and a
``host`` with its port, the all-zero ``playerGroup``, a light controller
with only ``masterValue``, ...).

Regenerate the snapshot with ``LOXONE_UPDATE_BASELINE=1`` and review its diff.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.loxone.audioserver import AudioServer, audioserver_hosts, zone_player
from tests.test_controls_baseline import _collect

FIXTURE = Path(__file__).parent / "fixtures" / "LoxAPP3_real_shapes.json"
SNAPSHOT = Path(__file__).parent / "snapshots" / "controls_real_shapes.json"
# In the fixture, but not in the structure file documentation 17.3.
UNDOCUMENTED = {"CentralPresence", "PvProductionForecast"}
# Logged because the test has no Miniserver to ask for its settings.
EXPECTED_ERRORS = "Miniserver not reachable"


@pytest.fixture
def loxapp3() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _control_of(structure: dict, kind: str) -> tuple[str, dict]:
    return next((uuid, c) for uuid, c in structure["controls"].items() if c["type"] == kind)


def _types_by_uuid(structure: dict) -> dict[str, str]:
    types = {}

    def walk(uuid: str, control: dict) -> None:
        types[uuid] = control["type"]
        for state in (control.get("states") or {}).values():
            if isinstance(state, str):
                types.setdefault(state, control["type"])
        for sub_uuid, sub in (control.get("subControls") or {}).items():
            walk(sub_uuid, sub)

    for uuid, control in structure["controls"].items():
        walk(uuid, control)
    for control in structure["controls"].values():
        details = control.get("details") or {}
        if control["type"] == "IntercomV2" and details.get("deviceUuid"):
            types[f"{structure['msInfo']['serialNr']}_{details['deviceUuid']}"] = "IntercomV2"
        for window in details.get("windows") or []:
            if isinstance(window, dict) and window.get("uuid"):
                types.setdefault(window["uuid"], control["type"])
    return types


@pytest.fixture
async def real_entry(hass, mock_connection, mock_entry, setup_loxone_entry, monkeypatch, caplog):
    caplog.set_level(logging.WARNING, logger="custom_components.loxone")
    monkeypatch.setattr(AudioServer, "start", lambda self, create: None)
    entry = MockConfigEntry(domain="loxone", version=mock_entry.version, data=dict(mock_entry.data),
                            options={**mock_entry.options, "audioserver": True, "generate_schedule_calendars": True,
                                     "generate_lightcontroller_subcontrols": True})
    return await setup_loxone_entry(entry)


async def test_setup_without_errors_and_every_type(hass, real_entry, loxapp3, caplog):
    errors = [r.getMessage() for r in caplog.records
              if r.name.startswith("custom_components.loxone") and r.levelno >= logging.ERROR
              and EXPECTED_ERRORS not in r.getMessage()]
    assert errors == []
    types = _types_by_uuid(loxapp3)
    covered = set()
    for entry in er.async_get(hass).entities.values():
        if entry.platform != "loxone":
            continue
        for uuid in sorted(types, key=len, reverse=True):
            if entry.unique_id == uuid or entry.unique_id.startswith((f"{uuid}-", f"{uuid}_")):
                covered.add(types[uuid])
                break
    expected = {c["type"] for c in loxapp3["controls"].values()} - UNDOCUMENTED
    assert expected - covered == set()


def _entity(hass, domain: str, unique_id: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(domain, "loxone", unique_id)
    assert entity_id, unique_id
    return entity_id


async def test_wallbox_mode_entities_keep_their_display_mode(hass, real_entry, loxapp3):
    # details.modes [{"id": 1, "setByLogic": false}] used to replace the
    # number's and the text's ``mode`` (box / text) with that dict.
    uuid, _ = _control_of(loxapp3, "Wallbox2")
    limit = hass.states.get(_entity(hass, "number", f"{uuid}-mode-1-limit"))
    name = hass.states.get(_entity(hass, "text", f"{uuid}-mode-1-name"))
    assert limit.attributes["mode"] == "box"
    assert name.attributes["mode"] == "text"
    assert limit.attributes["min"] == 1.56 and limit.attributes["max"] == 18.0


async def test_room_controller_override_reason_is_unknown_until_sent(hass, real_entry, loxapp3):
    _, control = _control_of(loxapp3, "IRoomControllerV2")
    state = hass.states.get(_entity(hass, "sensor", control["states"]["overrideReason"]))
    assert state.state == "unknown"


async def test_audio_zone_from_real_details(hass, real_entry, loxapp3):
    uuid, control = _control_of(loxapp3, "AudioZoneV2")
    server, player = zone_player(control)
    host = audioserver_hosts(loxapp3)[server]
    assert player == 1 and host.endswith(":7091")
    assert loxapp3["mediaServer"][server]["deviceType"] == "Wireless Speaker"
    zone = hass.states.get(_entity(hass, "media_player", uuid))
    # playerGroup is the all-zero uuid: not in a group.
    assert "player_group" not in zone.attributes
    assert er.async_get(hass).async_get_entity_id("sensor", "loxone", f"{uuid}-group") is None
    speakers = hass.states.get(_entity(hass, "sensor", f"{uuid}-speaker_config"))
    assert speakers.state == "Stereo extension, Any speaker, Bluetooth supported"
    assert _entity(hass, "switch", f"{uuid}-loudness")


async def test_light_controller_with_only_a_master_value(hass, real_entry, loxapp3):
    uuid, control = _control_of(loxapp3, "LightControllerV2")
    assert "masterColor" not in control["details"]
    master = control["details"]["masterValue"]
    registry = er.async_get(hass)
    entry = registry.async_get(_entity(hass, "light", master))
    assert entry.disabled_by is None and entry.original_name.endswith("Master brightness")
    assert registry.async_get_entity_id("light", "loxone", f"{uuid}/masterColor") is None


async def test_entities_match_the_snapshot(hass, real_entry):
    text = json.dumps(_collect(hass), indent=2, sort_keys=True, default=str) + "\n"
    if os.environ.get("LOXONE_UPDATE_BASELINE") == "1":
        SNAPSHOT.write_text(text, encoding="utf-8")
        return
    assert SNAPSHOT.exists(), "no snapshot yet: run with LOXONE_UPDATE_BASELINE=1"
    assert SNAPSHOT.read_text(encoding="utf-8") == text
