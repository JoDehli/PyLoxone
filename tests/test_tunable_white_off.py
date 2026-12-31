"""The documented hsv(0,0,0) off value must be written to HA."""
from types import SimpleNamespace
from unittest.mock import Mock

from custom_components.loxone.lights.colorpickers import TunableWhiteLight


async def test_tunable_white_off_updates_state():
    picker = TunableWhiteLight({
        "uuidAction": "white", "name": "White", "type": "ColorPickerV2",
        "states": {"color": "color"}, "async_add_devices": Mock(),
    })
    picker.async_schedule_update_ha_state = Mock()
    await picker.event_handler(SimpleNamespace(data={"color": "temp(70,3000)"}))
    assert picker.is_on
    picker.async_schedule_update_ha_state.reset_mock()
    await picker.event_handler(SimpleNamespace(data={"color": "hsv(0,0,0)"}))
    assert not picker.is_on
    picker.async_schedule_update_ha_state.assert_called_once()
