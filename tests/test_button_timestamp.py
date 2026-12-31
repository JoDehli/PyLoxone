"""A pushbutton timestamp represents a press, not an idle state or release."""

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock

from custom_components.loxone.button import LoxoneButton


async def test_pushbutton_timestamp_only_changes_on_press(freezer):
    button = LoxoneButton({
        "uuidAction": "button", "name": "Button", "type": "Pushbutton",
        "states": {"active": "active"},
    })
    button.async_schedule_update_ha_state = Mock()
    await button.event_handler(SimpleNamespace(data={"active": 0.0}))
    assert button.state is None
    await button.event_handler(SimpleNamespace(data={"active": 1.0}))
    first = button.state
    assert first is not None
    freezer.tick(timedelta(seconds=1))
    await button.event_handler(SimpleNamespace(data={"active": 0.0}))
    assert button.state == first
    assert button.extra_state_attributes["new_state"] is False
    freezer.tick(timedelta(seconds=1))
    await button.event_handler(SimpleNamespace(data={"active": 1.0}))
    assert button.state != first
