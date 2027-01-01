"""The ``loxone_icon`` attribute: the icon a control was given in Loxone Config."""

from __future__ import annotations

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.loxone import LoxoneEntity
from custom_components.loxone.const import DOMAIN
from custom_components.loxone.switch import LoxoneIntercomSubControl, LoxoneSwitch


def _control(**extra) -> dict:
    return {
        "uuidAction": "u",
        "name": "Hall",
        "type": "Switch",
        "room": "r",
        "cat": "c",
        "states": {"active": "u-active"},
        "details": {},
        **extra,
    }


@pytest.mark.parametrize("entity_class", [LoxoneSwitch, LoxoneIntercomSubControl])
def test_control_entities(entity_class):
    entity = entity_class(_control(defaultIcon="IconsFilled/house.svg"))
    assert entity.extra_state_attributes["loxone_icon"] == "IconsFilled/house.svg"
    # Home Assistant's own icon is left alone.
    assert entity.icon is None


@pytest.mark.parametrize("extra", [{}, {"defaultIcon": None}, {"defaultIcon": ""}, {"defaultIcon": 3}])
def test_no_attribute_without_an_icon(extra):
    assert "loxone_icon" not in LoxoneSwitch(_control(**extra)).extra_state_attributes
    assert "loxone_icon" not in LoxoneEntity(**_control(**extra)).extra_state_attributes


async def test_only_entities_of_controls_with_an_icon(
    hass, loxapp3, mock_connection, mock_entry, setup_loxone_entry, monkeypatch
):
    uuid, control = next((u, c) for u, c in loxapp3["controls"].items() if c["type"] == "Switch")
    meter = next(c for c in loxapp3["controls"].values() if c["type"] == "Meter")
    monkeypatch.setitem(control, "defaultIcon", "IconsFilled/house.svg")
    monkeypatch.setitem(meter, "defaultIcon", "IconsFilled/meter.svg")
    await setup_loxone_entry(mock_entry)

    # Attributes only show once the entities have a value.
    for state_uuid in (*control["states"].values(), *meter["states"].values()):
        mock_connection.feed(state_uuid, 1)
    await hass.async_block_till_done()

    switch = er.async_get(hass).async_get_entity_id("switch", DOMAIN, uuid)
    assert hass.states.get(switch).attributes["loxone_icon"] == "IconsFilled/house.svg"
    # Every value of a meter has the icon.
    by_uuid = {
        state.attributes["uuid"]: state.attributes["loxone_icon"]
        for state in hass.states.async_all()
        if "loxone_icon" in state.attributes
    }
    meter_values = {meter["states"][key] for key in ("total", "totalNeg", "storage")}
    assert meter_values <= set(by_uuid) <= {uuid, *meter["states"].values()}
    assert {by_uuid[value] for value in meter_values} == {"IconsFilled/meter.svg"}
