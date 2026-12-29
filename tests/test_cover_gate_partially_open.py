"""The ``loxone.gate_partially_open`` action exists for Gates since 14.2.6.12."""

from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceNotSupported
from homeassistant.helpers import entity_registry as er

from custom_components.loxone.const import SUPPORT_GATE_PARTIALLY_OPEN
from custom_components.loxone.controls.covers import _can_open_partially

GATE = "63746c3a-017f-9726-ffff-56e204761746000127"
WINDOW = "63746c3a-017b-9746-ffff-8656e2057696000123"


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ([14, 2, 6, 12], True),
        (["17", "3", "4", "1"], True),
        ([14, 2, 6, 11], False),
        ([9, 3, 1, 1], False),
        ([], False),
        (None, False),
        (["x"], False),
    ],
)
def test_version_check(version, expected):
    assert _can_open_partially({"softwareVersion": version}) is expected


async def _setup(hass, setup_loxone_entry, mock_entry, uuid=GATE):
    await setup_loxone_entry(mock_entry)
    return er.async_get(hass).async_get_entity_id("cover", "loxone", uuid)


async def _call(hass, entity_id):
    await hass.services.async_call("loxone", "gate_partially_open", {"entity_id": entity_id}, blocking=True)
    await hass.async_block_till_done()


async def test_gate_sends_the_command(hass, loxapp3, monkeypatch, mock_connection, mock_entry, setup_loxone_entry):
    monkeypatch.setitem(loxapp3, "softwareVersion", [17, 3, 4, 1])
    gate = await _setup(hass, setup_loxone_entry, mock_entry)
    assert hass.states.get(gate).attributes["supported_features"] & SUPPORT_GATE_PARTIALLY_OPEN

    await _call(hass, gate)
    assert mock_connection.sent == [{"uuid": GATE, "value": "partiallyOpen", "code": None}]


@pytest.mark.parametrize(("version", "uuid"), [([14, 2, 6, 11], GATE), ([17, 3, 4, 1], WINDOW)])
async def test_rejected_without_support(
    hass, loxapp3, monkeypatch, mock_connection, mock_entry, setup_loxone_entry, version, uuid
):
    """An older Miniserver, or a cover that is not a Gate."""
    monkeypatch.setitem(loxapp3, "softwareVersion", version)
    entity_id = await _setup(hass, setup_loxone_entry, mock_entry, uuid)
    with pytest.raises(ServiceNotSupported):
        await _call(hass, entity_id)
    assert mock_connection.sent == []
