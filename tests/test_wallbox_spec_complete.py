"""Wallbox2 charging modes (updateMode) and details, Wallbox Manager node values (getNodeValue)."""

import json
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.exceptions import HomeAssistantError

from homeassistant.const import Platform

from custom_components.loxone import helpers
from custom_components.loxone.const import DOMAIN
from custom_components.loxone.controls import wallbox_manager
from custom_components.loxone.controls.wallbox2 import update_mode_command
from custom_components.loxone.controls.wallbox_manager import node_value_command, parse_node_values
from tests.spec_helpers import build, make_control, push

BOX = "wb000000-0000-0000-ffff000000000010"
MANAGER = "wb000000-0000-0000-ffff000000000011"

MODES = [{"id": 1, "name": "Solar", "value": 4.2, "setByLogic": False, "price": 0.25},
         {"id": 2, "name": "", "value": 11, "setByLogic": True},
         {"id": 3, "name": "Night & day", "value": 7.4, "setByLogic": False, "price": 0.3, "icon": 12}]


def _wallbox(**details):
    return make_control("Wallbox2", BOX, ["enabled", "mode", "limit", "modes"], name="Carport",
                        details={"min": 1.4, "max": 11.0, "modes": MODES, **details})


def setup_function():
    helpers.device_registry.clear()
    wallbox_manager.POLLERS.clear()


def test_update_mode_command():
    assert update_mode_command(MODES[0], limit=5) == "updateMode/1/5/Solar/0.25"
    assert update_mode_command(MODES[1], name="Fast") == "updateMode/2/11/Fast"
    assert update_mode_command(MODES[2], price=0.35) == "updateMode/3/7.4/Night%20%26%20day/0.35/12"


async def test_mode_entities():
    numbers = build(Platform.NUMBER, _wallbox())
    keys = numbers.by_key()
    # Mode 2 is set by logic: no limit entity; it has no price either.
    assert {k for k in keys if k.startswith("mode-")} == {"mode-1-limit", "mode-1-price", "mode-3-limit",
                                                          "mode-3-price"}
    limit = keys["mode-1-limit"]
    assert limit.name == "Carport Mode 1 limit"
    assert limit.native_value == 4.2
    assert limit.native_max_value == 11.0
    await limit.async_set_native_value(30)
    assert numbers.sent == ["updateMode/1/11/Solar/0.25"]
    await keys["mode-3-price"].async_set_native_value(0.4)
    assert numbers.sent[-1] == "updateMode/3/7.4/Night%20%26%20day/0.4/12"

    texts = build(Platform.TEXT, _wallbox())
    names = texts.by_key()
    assert set(names) == {"mode-1-name", "mode-2-name", "mode-3-name"}
    assert names["mode-2-name"].native_value == ""
    await names["mode-2-name"].async_set_value("Fast")
    assert texts.sent == ["updateMode/2/11/Fast"]


async def test_mode_entities_follow_the_modes_state():
    texts = build(Platform.TEXT, _wallbox()).by_key()
    renamed = [dict(MODES[0], name="Sun")]
    await push(list(texts.values()), modes=json.dumps(renamed))
    assert texts["mode-1-name"].native_value == "Sun"
    assert texts["mode-1-name"].extra_state_attributes["mode_name"] == "Sun"


def test_switch_has_the_details():
    switch = build(Platform.SWITCH, _wallbox(connectedInputs=0b10011, ocpp={"name": "OCPP Plugin"}, icon=7))[0]
    attributes = switch.extra_state_attributes
    assert attributes["connected_inputs"] == ["allow_charging", "vehicle_connected", "charge_active"]
    assert attributes["ocpp"] == "OCPP Plugin"
    assert attributes["icon_id"] == 7


def _manager():
    nodes = [{"uuid": "g-1", "nodeType": "Group", "title": "Garage", "actualState": "actual0",
              "limitedByState": "limitedBy0",
              "nodes": [{"uuid": "w-1", "nodeType": "Wallbox", "title": "Left", "ctrlUuid": BOX}]}]
    return make_control("WallboxManager", MANAGER, ["Cp", "Ap", "actual0", "limitedBy0"], details={"nodes": nodes},
                        name="Manager")


def test_parse_node_values():
    body = json.dumps({"LL": {"control": f"dev/sps/io/{MANAGER}/getNodeValue/g-1;w-1", "Code": "200",
                              "value": json.dumps({"g-1": {"fuse": 22, "used": 7.5},
                                                   "w-1": {"assignedl": 3, "used": 2.5, "limitedBy": 2,
                                                           "demand": True, "priority": 0}})}})
    values = parse_node_values(body)
    assert values["w-1"]["assigned"] == 3
    assert values["g-1"] == {"fuse": 22, "used": 7.5}
    assert node_value_command(MANAGER, ["g-1", "w-1"]) == f"jdev/sps/io/{MANAGER}/getNodeValue/g-1;w-1"


async def test_node_entities_are_polled(hass):
    sensors = build(Platform.SENSOR, _manager()).by_key()
    flags = build(Platform.BINARY_SENSOR, _manager()).by_key()
    node_keys = {k for k in [*sensors, *flags] if k.startswith("node-")}
    assert node_keys == {"node-g-1-used", "node-g-1-fuse", "node-w-1-used", "node-w-1-assigned",
                         "node-w-1-limitedby", "node-w-1-demand", "node-w-1-priority"}
    used = sensors["node-w-1-used"]
    assert used.name == "Manager Left used power"
    assert used.available is False

    reply = json.dumps({"LL": {"control": f"dev/sps/io/{MANAGER}/getNodeValue/g-1;w-1", "Code": "200",
                               "value": {"g-1": {"fuse": 22, "used": 7.5},
                                         "w-1": {"assigned": 3, "used": 2.5, "limitedBy": 3, "demand": 1,
                                                 "priority": 0}}}})
    api = Mock(is_connected=True, _request_bare_reply=AsyncMock(return_value=reply))
    hass.data[DOMAIN] = {"entry": Mock(api=api)}
    entities = [used, sensors["node-w-1-limitedby"], sensors["node-g-1-fuse"], flags["node-w-1-demand"],
                flags["node-w-1-priority"]]
    for entity in entities:
        entity.hass = hass
        entity.platform = Mock(config_entry=Mock(entry_id="entry"))
    poller = used.poller
    assert poller is flags["node-w-1-demand"].poller  # one request for both platforms
    for entity in entities:
        poller.add(entity)
    await hass.async_block_till_done()
    api._request_bare_reply.assert_awaited()
    assert api._request_bare_reply.await_args.args[0] == f"jdev/sps/io/{MANAGER}/getNodeValue/g-1;w-1"
    assert used.available and used.native_value == 2.5
    assert sensors["node-w-1-limitedby"].native_value == "eco, strand"
    assert sensors["node-g-1-fuse"].native_value == 22
    assert flags["node-w-1-demand"].is_on is True and flags["node-w-1-priority"].is_on is False

    api._request_bare_reply.side_effect = TimeoutError
    await poller._refresh()
    assert used.available is False
    for entity in entities:
        poller.remove(entity)
    assert poller._unsub is None


async def test_mode_edit_refused_while_the_limit_is_unknown():
    control = _wallbox(modes=[{"id": 1, "name": "Solar"}])
    texts = build(Platform.TEXT, control)
    with pytest.raises(HomeAssistantError):
        await texts.by_key()["mode-1-name"].async_set_value("Sun")
    assert texts.sent == []


def test_no_mode_limits_without_a_valid_range():
    keys = build(Platform.NUMBER, _wallbox(min=None)).by_key()
    assert not [k for k in keys if k.endswith("-limit") and k.startswith("mode-")]
    assert "mode-1-price" in keys
