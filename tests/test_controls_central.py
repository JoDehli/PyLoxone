"""Central objects (structure file spec V17)."""

from __future__ import annotations

import pytest

from _controls import control, entity_id, structure_with

MISSING_MEMBER = "63746c3a-0113-9767-ffff-a616c6f7573000019"  # not in the structure file


def _central(control_type: str, name: str, members: list[str]) -> dict:
    return control(control_type, name, details={"controls": [{"uuid": u, "id": i} for i, u in enumerate(members, 1)]})


CENTRAL_LIGHT = _central("CentralLightController", "All Lights", [])


@pytest.fixture
def loxapp3(loxapp3):
    # The light controller member refers to a control of the harness.
    harness_light = next(u for u, c in loxapp3["controls"].items() if c["type"] == "LightControllerV2")
    CENTRAL_LIGHT["details"]["controls"] = [{"uuid": harness_light, "id": 1}, {"uuid": MISSING_MEMBER, "id": 2}]
    return structure_with(loxapp3, CENTRAL_LIGHT)


@pytest.fixture
async def setup(hass, mock_connection, mock_entry, setup_loxone_entry):
    await setup_loxone_entry(mock_entry)
    return mock_connection


def _commands(setup) -> list:
    return [(c["uuid"], c["value"]) for c in setup.sent]


async def test_member_names(hass, setup):
    lights = hass.states.get(entity_id(hass, "sensor", CENTRAL_LIGHT["uuidAction"]))
    assert lights.state == "2"
    # Members missing from the structure file are listed by uuid.
    assert lights.attributes["controls"] == ["Living Light Controller", MISSING_MEMBER]


async def test_central_buttons(hass, setup):
    for command in ("on", "reset"):
        button = entity_id(hass, "button", f"{CENTRAL_LIGHT['uuidAction']}-cmd-{command}")
        await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
    await hass.async_block_till_done()
    assert _commands(setup) == [(CENTRAL_LIGHT["uuidAction"], cmd) for cmd in ("on", "reset")]
