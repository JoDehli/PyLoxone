"""Tilt-capable blind features must be available before the first state."""
import pytest
from homeassistant.components.cover import CoverEntityFeature

from custom_components.loxone.cover import LoxoneJalousie


@pytest.mark.parametrize(("animation", "states", "expected"), [
    (0, {"shadePosition": "shade"}, True),
    (0, {}, False),
    (1, {"shadePosition": "shade"}, False),
])
def test_blind_tilt_feature_independent_of_value(animation, states, expected):
    blind = LoxoneJalousie({
        "uuidAction": "blind", "name": "Blind", "type": "Jalousie",
        "states": states, "details": {"animation": animation},
    }, None)
    assert bool(blind.supported_features & CoverEntityFeature.SET_TILT_POSITION) is expected
    assert blind.current_cover_tilt_position is None
