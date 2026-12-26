"""The integration over structure files in the shapes real Miniservers send.

``fixtures/LoxAPP3_real_shapes.json`` and ``LoxAPP3_real_shapes_2.json`` come
from the LoxAPP3.json of two real installations (Miniserver 17.x),
anonymised by ``scripts/anonymise-structure``: uuids, serial numbers,
addresses and every name are replaced; states, details and their values
are as the Miniserver sent them. One control of each type, and in the
second every audio zone and player group (three groups of linked zones).
The synthetic harness fixture misses many of these shapes
(``details.modes`` of a Wallbox2, ``mediaServer`` with ``subType`` and a
``host`` with its port, the all-zero ``playerGroup`` and ``server``, a light
controller with only ``masterValue``, ...).

Regenerate the snapshots with ``LOXONE_UPDATE_BASELINE=1`` and review their diff.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.helpers.entity_platform import async_get_platforms

from custom_components.loxone.audio import AudioMetadataCoordinator
from custom_components.loxone.const import CONF_AUDIOSERVER_HOST
from tests.test_controls_baseline import _collect

HERE = Path(__file__).parent
FIXTURES = {
    "one": (HERE / "fixtures" / "LoxAPP3_real_shapes.json", HERE / "snapshots" / "controls_real_shapes.json"),
    "two": (HERE / "fixtures" / "LoxAPP3_real_shapes_2.json", HERE / "snapshots" / "controls_real_shapes_2.json"),
}
BOTH = pytest.mark.parametrize("loxapp3", list(FIXTURES), indirect=True)
# In the fixtures, but not in the structure file documentation 17.3.
UNDOCUMENTED = {"AudioPlayerGroup", "CentralPresence", "PvProductionForecast"}
# Logged because the test has no Miniserver to ask for its settings.
EXPECTED_ERRORS = "Miniserver not reachable"


@pytest.fixture
def loxapp3(request) -> dict:
    path, _ = FIXTURES[getattr(request, "param", "one")]
    return json.loads(path.read_text(encoding="utf-8"))


def _controls_of(structure: dict, kind: str) -> list[tuple[str, dict]]:
    return [(uuid, c) for uuid, c in structure["controls"].items() if c["type"] == kind]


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
    started = []
    # PyLoxone-Audio with an Audioserver host (metadata only): its listener is not started.
    monkeypatch.setattr(AudioMetadataCoordinator, "async_start", lambda self, hass, entry: started.append(self))
    entry = MockConfigEntry(domain="loxone", version=mock_entry.version, data=dict(mock_entry.data),
                            options={**mock_entry.options, CONF_AUDIOSERVER_HOST: "audioserver.local",
                                     "generate_schedule_calendars": True,
                                     "generate_lightcontroller_subcontrols": True})
    entry.audioservers_started = started
    return await setup_loxone_entry(entry)


def _zone_player(hass, unique_id: str):
    """The media player entity object of an AudioZoneV2."""
    for platform in async_get_platforms(hass, "loxone"):
        for entity in platform.entities.values():
            if entity.unique_id == unique_id and platform.domain == "media_player":
                return entity
    raise AssertionError(unique_id)


def _entity(hass, domain: str, unique_id: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(domain, "loxone", unique_id)
    assert entity_id, unique_id
    return entity_id


@BOTH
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


@BOTH
async def test_wallbox_mode_entities_keep_their_display_mode(hass, real_entry, loxapp3):
    # details.modes [{"id": 1, "setByLogic": false}] used to replace the
    # number's and the text's ``mode`` (box / text) with that dict.
    wallboxes = _controls_of(loxapp3, "Wallbox2")
    assert wallboxes
    for uuid, control in wallboxes:
        for mode in control["details"].get("modes") or []:
            # 99 is the manual mode; only 1-5 are configurable, and not when logic sets them.
            if mode.get("setByLogic") or not 1 <= mode["id"] <= 5:
                continue
            limit = hass.states.get(_entity(hass, "number", f"{uuid}-mode-{mode['id']}-limit"))
            name = hass.states.get(_entity(hass, "text", f"{uuid}-mode-{mode['id']}-name"))
            assert limit.attributes["mode"] == "box"
            assert name.attributes["mode"] == "text"
            assert limit.attributes["min"] == control["details"]["min"]
            assert limit.attributes["max"] == control["details"]["max"]


@BOTH
async def test_room_controller_override_reason_is_unknown_until_sent(hass, real_entry, loxapp3):
    for _, control in _controls_of(loxapp3, "IRoomControllerV2"):
        state = hass.states.get(_entity(hass, "sensor", control["states"]["overrideReason"]))
        assert state.state == "unknown"


@BOTH
async def test_light_controller_master_and_mood(hass, real_entry, loxapp3):
    registry = er.async_get(hass)
    for uuid, control in _controls_of(loxapp3, "LightControllerV2"):
        master = (control.get("details") or {}).get("masterValue")
        if master:
            entry = registry.async_get(_entity(hass, "light", master))
            assert entry.disabled_by is None and entry.original_name.endswith("Master brightness")
        if "masterColor" not in (control.get("details") or {}):
            assert registry.async_get_entity_id("light", "loxone", f"{uuid}/masterColor") is None
        # No options before the Miniserver sends moodList.
        assert hass.states.get(_entity(hass, "select", f"{uuid}-mood")).state == "unavailable"


@pytest.mark.parametrize("loxapp3", ["one"], indirect=True)
async def test_a_zone_outside_a_group(hass, real_entry, loxapp3):
    ((uuid, control),) = _controls_of(loxapp3, "AudioZoneV2")
    # PyLoxone-Audio binds the zone to its Audioserver player by details.playerid.
    player = _zone_player(hass, uuid)
    assert player._audio_player_id == control["details"]["playerid"] == 1
    assert player._audio_metadata is real_entry.audioservers_started[0]
    assert loxapp3["mediaServer"][control["details"]["server"]]["deviceType"] == "Wireless Speaker"
    zone = hass.states.get(_entity(hass, "media_player", uuid))
    # playerGroup is the all-zero uuid: not in a group.
    assert "player_group" not in zone.attributes and "group_members" not in zone.attributes
    assert er.async_get(hass).async_get_entity_id("sensor", "loxone", f"{uuid}-group") is None
    speakers = hass.states.get(_entity(hass, "sensor", f"{uuid}-speaker_config"))
    assert speakers.state == "Stereo extension, Any speaker, Bluetooth supported"


@pytest.mark.parametrize("loxapp3", ["two"], indirect=True)
async def test_zones_in_player_groups(hass, real_entry, loxapp3):
    zones = _controls_of(loxapp3, "AudioZoneV2")
    groups = {uuid for uuid, _ in _controls_of(loxapp3, "AudioPlayerGroup")}
    assert len(zones) == 7 and len(groups) == 3
    devices = dr.async_get(hass)
    for uuid, control in zones:
        details = control["details"]
        state = hass.states.get(_entity(hass, "media_player", uuid))
        assert state.attributes["player_group"] == details["playerGroup"] and details["playerGroup"] in groups
        linked = [g["uuid"] for g in details["groupObjects"]]
        assert state.attributes["group_members"] == [_entity(hass, "media_player", u) for u in [uuid, *linked]]
        group = hass.states.get(_entity(hass, "sensor", f"{uuid}-group"))
        assert group.state == details["groupName"]
        assert group.attributes["zone_uuids"] == linked
        # Every zone is on the one Audioserver of the options, also those whose server is the all-zero uuid.
        assert _zone_player(hass, uuid)._audio_player_id == details["playerid"]
    assert sum(1 for _, c in zones if c["details"]["server"].strip("0-") == "") == 2
    assert len(real_entry.audioservers_started) == 1
    # The zones of a group are connected devices of one zone of the group.
    for group in groups:
        members = [uuid for uuid, c in zones if c["details"]["playerGroup"] == group]
        parents = {devices.async_get_device_by_identifier(("loxone", uuid), real_entry.entry_id).via_device_id
                   for uuid in members}
        heads = [uuid for uuid in members
                 if devices.async_get_device_by_identifier(("loxone", uuid), real_entry.entry_id).id in parents]
        assert len(heads) == 1, (group, members)


@BOTH
async def test_entities_match_the_snapshot(hass, real_entry, loxapp3, request):
    _, snapshot = FIXTURES[request.node.callspec.params["loxapp3"]]
    text = json.dumps(_collect(hass), indent=2, sort_keys=True, default=str) + "\n"
    if os.environ.get("LOXONE_UPDATE_BASELINE") == "1":
        snapshot.write_text(text, encoding="utf-8")
        return
    assert snapshot.exists(), "no snapshot yet: run with LOXONE_UPDATE_BASELINE=1"
    assert snapshot.read_text(encoding="utf-8") == text
