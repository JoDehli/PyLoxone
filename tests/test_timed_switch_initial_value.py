"""The timer duration alone gives no information about the switch state."""
from types import SimpleNamespace
from unittest.mock import Mock

from custom_components.loxone.switch import LoxoneTimedSwitch


async def test_timed_switch_waits_for_remaining_time():
    switch = LoxoneTimedSwitch({
        "uuidAction": "timer", "name": "Timer", "type": "TimedSwitch",
        "states": {"deactivationDelay": "remaining", "deactivationDelayTotal": "total"},
    })
    switch.async_schedule_update_ha_state = Mock()
    await switch.event_handler(SimpleNamespace(data={"total": 60.0}))
    assert not switch.available
    await switch.event_handler(SimpleNamespace(data={"remaining": 0.0}))
    assert switch.available
    assert switch.is_on is False
    await switch.event_handler(SimpleNamespace(data={"remaining": 30.0}))
    assert switch.is_on is True
