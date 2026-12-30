"""The sidebar panel's WebSocket commands."""

from __future__ import annotations

import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.loxone import websocket
from custom_components.loxone.const import DOMAIN


@pytest.fixture
async def client(hass, mock_connection, mock_entry, setup_loxone_entry, hass_ws_client):
    await setup_loxone_entry(mock_entry)
    return await hass_ws_client(hass)


async def _call(client, command, **data):
    await client.send_json_auto_id({"type": f"loxone/{command}", **data})
    return await client.receive_json()


def _controls(hass, entry):
    return hass.data[DOMAIN][entry.entry_id].miniserver.lox_config.json["controls"]


@pytest.mark.parametrize(
    ("command", "data"),
    [
        ("list_entries", {}),
        ("get_devices", {}),
        ("get_areas", {}),
        ("get_status", {}),
        ("get_control_detail", {"uuid": "x"}),
        ("get_structure", {}),
        ("subscribe_events", {}),
        ("subscribe_logs", {}),
    ],
)
async def test_admin_only(
    hass, mock_connection, mock_entry, setup_loxone_entry, hass_ws_client, hass_read_only_access_token, command, data
):
    await setup_loxone_entry(mock_entry)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    answer = await _call(client, command, **data)
    assert answer["success"] is False
    assert answer["error"]["code"] == "unauthorized"


@pytest.mark.parametrize("command", ["get_devices", "get_areas", "get_status", "get_structure", "subscribe_events"])
async def test_unknown_miniserver(client, command):
    answer = await _call(client, command, miniserver="unknown")
    assert answer["error"]["code"] == "not_connected"


async def test_unloaded_entry(hass, client, mock_entry):
    assert await hass.config_entries.async_unload(mock_entry.entry_id)
    (entry,) = (await _call(client, "list_entries"))["result"]["entries"]
    assert (entry["state"], entry["loaded"], entry["connected"]) == ("not_loaded", False, False)
    assert entry["entities_total"] > 0
    assert (await _call(client, "get_devices"))["error"]["code"] == "not_connected"


async def test_overview_lists_every_miniserver(hass, client, mock_entry, loxapp3):
    failed = MockConfigEntry(domain=DOMAIN, version=5, title="Failed", options={"host": "192.0.2.2"}, unique_id="F")
    failed.add_to_hass(hass)
    failed.mock_state(hass, ConfigEntryState.SETUP_RETRY, "no answer")
    MockConfigEntry(
        domain=DOMAIN, version=5, title="Off", unique_id="OFF", disabled_by=ConfigEntryDisabler.USER
    ).add_to_hass(hass)
    # Left behind by the failed setup, must not count as loaded.
    hass.data[DOMAIN][failed.entry_id] = hass.data[DOMAIN][mock_entry.entry_id]

    entries = (await _call(client, "list_entries"))["result"]["entries"]
    running, retry, disabled = entries
    assert (running["loaded"], running["connected"], running["disabled"]) == (True, True, False)
    assert running["controls_count"] == len(loxapp3["controls"])
    assert (retry["host"], retry["state"], retry["reason"]) == ("192.0.2.2", "setup_retry", "no answer")
    assert (retry["loaded"], retry["connected"], retry["controls_count"]) == (False, False, 0)
    assert (disabled["disabled"], disabled["loaded"]) == (True, False)

    hass.data[DOMAIN][mock_entry.entry_id].connection_available = False
    running = (await _call(client, "list_entries"))["result"]["entries"][0]
    assert (running["loaded"], running["connected"]) == (True, False)


async def test_overview_commands(hass, client, mock_entry, loxapp3):
    entries = (await _call(client, "list_entries"))["result"]["entries"]
    assert [e["miniserver"] for e in entries] == [mock_entry.entry_id]

    structure = (await _call(client, "get_structure"))["result"]
    assert len(structure["controls"]) == len(loxapp3["controls"])
    assert len((await _call(client, "get_areas"))["result"]["rooms"]) == len(loxapp3["rooms"])

    status = (await _call(client, "get_status"))["result"]
    assert status["connection_state"] == "connected"
    assert status["controls_count"] == len(loxapp3["controls"])
    assert status["entities_total"] == status["entities_enabled"] + status["entities_disabled"] > 0

    hass.data[DOMAIN][mock_entry.entry_id].connection_available = False
    assert (await _call(client, "get_status"))["result"]["connection_state"] == "disconnected"


async def test_area_of_the_same_name(hass, client, loxapp3):
    from homeassistant.helpers import area_registry as ar

    uuid, room = next(iter(loxapp3["rooms"].items()))
    registry = ar.async_get(hass)
    area = registry.async_get_area_by_name(room["name"]) or registry.async_create(room["name"])
    rooms = (await _call(client, "get_areas"))["result"]["rooms"]
    assert next(r for r in rooms if r["uuid"] == uuid)["ha_area_id"] == area.id


async def test_rooms_without_entities(hass, client, mock_entry):
    structure = hass.data[DOMAIN][mock_entry.entry_id].miniserver.lox_config.json
    structure["rooms"]["empty"] = {"name": "Empty room"}
    rooms = (await _call(client, "get_areas"))["result"]["rooms"]
    assert next(r for r in rooms if r["uuid"] == "empty")["has_entities"] is False
    assert any(r["has_entities"] for r in rooms)


async def test_entities_belong_to_their_control(hass, client, mock_entry, loxapp3):
    """Plain, suffixed, state-based and foreign unique IDs."""
    switch = next(c for c in loxapp3["controls"].values() if c["type"] == "Switch")
    uuid = switch["uuidAction"]
    state_uuid = next(iter(switch["states"].values()))
    registry = er.async_get(hass)
    other = MockConfigEntry(domain=DOMAIN)
    other.add_to_hass(hass)
    suffixed = registry.async_get_or_create("sensor", DOMAIN, f"{uuid}-some-key", config_entry=mock_entry)
    by_state = registry.async_get_or_create("sensor", DOMAIN, state_uuid, config_entry=mock_entry)
    yaml = registry.async_get_or_create("sensor", DOMAIN, f"{uuid}-yaml")
    foreign = registry.async_get_or_create("sensor", DOMAIN, f"{uuid}-foreign", config_entry=other)
    longer = registry.async_get_or_create("sensor", DOMAIN, f"{uuid}0", config_entry=mock_entry)

    devices = (await _call(client, "get_devices"))["result"]["devices"]
    found = {e["entity_id"] for d in devices if d["uuid"] == uuid for e in d["ha_entities"]}
    assert {suffixed.entity_id, by_state.entity_id, yaml.entity_id} <= found
    assert registry.async_get_entity_id("switch", DOMAIN, uuid) in found
    assert not {foreign.entity_id, longer.entity_id} & {e["entity_id"] for d in devices for e in d["ha_entities"]}


async def test_control_detail_masks_logins(hass, client, mock_entry):
    control = next(iter(_controls(hass, mock_entry).values()))
    control["details"] = {"videoInfo": {"user": "cam", "pass": "geheim", "streamUrl": "/mjpg"}}
    detail = (await _call(client, "get_control_detail", uuid=control["uuidAction"]))["result"]
    assert detail["name"] == control["name"]
    info = detail["details"]["details"]["videoInfo"]
    assert info == {"user": "**REDACTED**", "pass": "**REDACTED**", "streamUrl": "/mjpg"}
    assert control["details"]["videoInfo"]["pass"] == "geheim"

    assert (await _call(client, "get_control_detail", uuid="unknown"))["error"]["code"] == "not_found"


async def test_monitor_keeps_miniservers_apart(hass, client, mock_entry, setup_loxone_entry):
    options = {**mock_entry.options, "host": "second.test"}
    second = await setup_loxone_entry(MockConfigEntry(domain=DOMAIN, version=5, options=options, unique_id="SECOND"))
    control = next(c for c in _controls(hass, second).values() if c["type"] == "Switch")
    state_uuid = next(iter(control["states"].values()))

    subscribed = await _call(client, "subscribe_events", miniserver=second.entry_id)
    assert subscribed["success"]
    await hass.data[DOMAIN][mock_entry.entry_id].api._fake_callback({state_uuid: 5.0})
    await hass.data[DOMAIN][second.entry_id].api._fake_callback({state_uuid: 1.0})
    event = (await client.receive_json())["event"]["events"][0]
    assert (event["uuid"], event["name"], event["value"]) == (state_uuid, control["name"], 1.0)

    await client.send_json_auto_id({"type": "unsubscribe_events", "subscription": subscribed["id"]})
    assert (await client.receive_json())["success"]
    await hass.data[DOMAIN][second.entry_id].api._fake_callback({state_uuid: 0.0})
    assert (await _call(client, "list_entries"))["success"]


@pytest.mark.parametrize("name", ["custom_components.loxone.sensor", "pyloxone_api.connection"])
async def test_logs(hass, client, name):
    subscribed = await _call(client, "subscribe_logs")
    # From another thread, as the executor jobs do.
    await hass.async_add_executor_job(logging.getLogger(name).warning, "Hallo %s", "Panel")
    event = (await client.receive_json())["event"]
    assert (event["name"], event["level"], event["message"]) == (name, "WARNING", "Hallo Panel")

    await client.send_json_auto_id({"type": "unsubscribe_events", "subscription": subscribed["id"]})
    assert (await client.receive_json())["success"]
    for logger in websocket.LOGGERS:
        assert not any(isinstance(h, websocket._PanelLogHandler) for h in logging.getLogger(logger).handlers)


@pytest.fixture
async def panels(hass, enable_custom_integrations):
    """The registered panels, with the frontend taken as loaded."""
    http = SimpleNamespace(async_register_static_paths=AsyncMock())
    hass.config.components.add("frontend")
    with patch.object(hass, "http", http, create=True):
        await websocket.async_setup_panel(hass)
    # Only the bundle is served, no folder.
    assert [c.path for c in http.async_register_static_paths.call_args.args[0]] == [str(websocket.PANEL_FILE)]
    return hass.data.setdefault(DATA_PANELS, {})


def _entry(hass, **options):
    entry = MockConfigEntry(domain=DOMAIN, version=5, options=options)
    entry.add_to_hass(hass)
    return entry


async def test_no_panel_without_frontend(hass):
    _entry(hass)
    await websocket.async_setup_panel(hass)
    await websocket.async_update_panel(hass)
    assert DOMAIN not in hass.data.get(DATA_PANELS, {})


async def test_panel_is_on_by_default_and_admin_only(hass, panels):
    _entry(hass)
    await websocket.async_update_panel(hass)
    await websocket.async_update_panel(hass)
    assert panels[DOMAIN].require_admin is True


async def test_panel_stays_while_one_entry_wants_it(hass, panels):
    first, second = _entry(hass), _entry(hass, show_panel=False)
    await websocket.async_update_panel(hass)
    assert DOMAIN in panels

    hass.config_entries.async_update_entry(first, options={"show_panel": False})
    await websocket.async_update_panel(hass)
    assert DOMAIN not in panels

    hass.config_entries.async_update_entry(second, options={"show_panel": True})
    await websocket.async_update_panel(hass)
    assert DOMAIN in panels


async def test_foreign_panel_is_left_alone(hass, panels):
    panels[DOMAIN] = foreign = SimpleNamespace(component_name="iframe")
    entry = _entry(hass)
    await websocket.async_update_panel(hass)
    hass.config_entries.async_update_entry(entry, options={"show_panel": False})
    await websocket.async_update_panel(hass)
    assert panels[DOMAIN] is foreign


async def test_option_disable_and_removal_apply_at_once(
    hass, mock_connection, mock_entry, setup_loxone_entry, panels
):
    """Through the real options flow and config entry lifecycle."""
    await setup_loxone_entry(mock_entry)
    entry_id = mock_entry.entry_id
    assert DOMAIN in panels

    for shown in (False, True):
        flow = await hass.config_entries.options.async_init(entry_id)
        values = {k: v for k, v in mock_entry.options.items() if k not in ("password", "sensor_device_class_keywords")}
        done = await hass.config_entries.options.async_configure(
            flow["flow_id"], {**values, "show_panel": shown, "sensor_device_classes": {}}
        )
        assert done["type"] == "create_entry"
        await hass.async_block_till_done()
        assert (DOMAIN in panels) is shown

    await hass.config_entries.async_set_disabled_by(entry_id, ConfigEntryDisabler.USER)
    assert DOMAIN not in panels
    await hass.config_entries.async_set_disabled_by(entry_id, None)
    await hass.async_block_till_done()
    assert DOMAIN in panels

    await hass.config_entries.async_remove(entry_id)
    await hass.async_block_till_done()
    assert DOMAIN not in panels
