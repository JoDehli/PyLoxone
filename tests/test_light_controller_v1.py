"""LightController V1 as a select entity (select.py, registered in controls/radio.py)."""

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from homeassistant.const import Platform

from custom_components.loxone.const import SENDDOMAIN
from custom_components.loxone.controls import SetupContext, build_control_entities
from custom_components.loxone.select import parse_scene_list

LOXCONFIG = {
    "rooms": {},
    "cats": {},
    "controls": {
        "lc1": {
            "type": "LightController",
            "uuidAction": "lc1",
            "name": "Living Lights",
            "room": "",
            "cat": "",
            "states": {"activeScene": "as", "sceneList": "sl"},
        },
    },
}


def _entity():
    (entity,) = build_control_entities(Platform.SELECT, SetupContext(None, None, None, LOXCONFIG, None))
    entity.hass = MagicMock()
    return entity


def _event(data):
    return SimpleNamespace(data=data)


def test_parse_scene_list_reads_number_and_name_pairs():
    assert parse_scene_list('1="Dinner",2="TV",7="Party"') == {1: "Dinner", 2: "TV", 7: "Party"}


def test_parse_scene_list_skips_malformed_entries():
    assert parse_scene_list('x="bad",3=,=4,5="ok"') == {5: "ok"}


def test_options_start_with_off_and_all_on_before_any_event():
    entity = _entity()

    assert entity.options == ["Off"] + [f"Scene {n}" for n in range(1, 9)] + ["All on"]


def test_scene_names_replace_default_labels():
    entity = _entity()
    with patch.object(entity, "async_schedule_update_ha_state"):
        asyncio.run(entity.event_handler(_event({"sl": '1="Dinner",2="TV"'})))

    assert "Dinner" in entity.options
    assert "TV" in entity.options
    assert "Scene 1" not in entity.options


def test_duplicate_scene_names_are_made_unique():
    entity = _entity()
    with patch.object(entity, "async_schedule_update_ha_state"):
        asyncio.run(entity.event_handler(_event({"sl": '1="Same",2="Same"'})))

    assert len(entity.options) == len(set(entity.options)) == 10
    assert "Same" in entity.options and "Same (2)" in entity.options


def test_active_scene_sets_current_option():
    entity = _entity()
    with patch.object(entity, "async_schedule_update_ha_state"):
        asyncio.run(entity.event_handler(_event({"sl": '1="Dinner"', "as": 1.0})))

    assert entity.current_option == "Dinner"


def test_unknown_active_scene_gives_no_option():
    entity = _entity()
    with patch.object(entity, "async_schedule_update_ha_state"):
        asyncio.run(entity.event_handler(_event({"as": 42})))

    assert entity.current_option is None


def test_selecting_sends_off_on_and_numbers():
    entity = _entity()
    with patch.object(entity, "async_schedule_update_ha_state"):
        asyncio.run(entity.event_handler(_event({"sl": '1="Dinner"'})))

    sent = []
    with patch.object(entity, "async_schedule_update_ha_state"):
        for option in ("Off", "All on", "Dinner"):
            asyncio.run(entity.async_select_option(option))
            sent.append(entity.hass.bus.async_fire.call_args.args)

    assert [args[1]["value"] for args in sent] == ["off", "on", "1"]
    assert all(args[0] == SENDDOMAIN for args in sent)
    assert all(args[1]["uuid"] == "lc1" for args in sent)


def test_unknown_option_sends_nothing():
    entity = _entity()
    asyncio.run(entity.async_select_option("Nonexistent"))

    entity.hass.bus.async_fire.assert_not_called()
