"""A range update must not mark a dimmer off before its position arrives."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from custom_components.loxone.lights.dimmer import EIBDimmer, LoxoneDimmer


@pytest.mark.parametrize("cls", [LoxoneDimmer, EIBDimmer])
async def test_dimmer_waits_for_position(cls):
    dimmer = cls({
        "uuidAction": "dimmer", "name": "Dimmer", "type": "Dimmer",
        "states": {"min": "min", "max": "max", "position": "pos"},
        "async_add_devices": Mock(),
    })
    dimmer.async_schedule_update_ha_state = Mock()
    await dimmer.event_handler(SimpleNamespace(data={"min": 0.0, "max": 100.0}))
    assert not dimmer.available
    await dimmer.event_handler(SimpleNamespace(data={"pos": 50.0}))
    assert dimmer.available
    assert dimmer.is_on is True
    await dimmer.event_handler(SimpleNamespace(data={"pos": 0.0}))
    assert dimmer.is_on is False
