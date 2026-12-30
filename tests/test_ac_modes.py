"""AC mode lists can be missing or incomplete while the control starts up."""

from types import SimpleNamespace

import pytest
from homeassistant.exceptions import ServiceValidationError

from custom_components.loxone.climate import LoxoneAcControl


def _ac(raw):
    ac = LoxoneAcControl.__new__(LoxoneAcControl)
    ac.uuidAction = "ac"
    ac._stateAttribUuids = {"fanspeeds": "f", "airflows": "s", "fan": "a", "ventMode": "b"}
    ac._stateAttribValues = {"f": raw, "s": raw, "a": 0, "b": 0}
    sent = []
    ac.hass = SimpleNamespace(bus=SimpleNamespace(fire=lambda domain, data: sent.append(data["value"])))
    return ac, sent


@pytest.mark.parametrize("raw", [None, "", "{", "null", "{}", '[null, {"id": 2}]'])
def test_invalid_ac_modes(raw):
    ac, sent = _ac(raw)
    assert ac.fan_modes is None
    assert ac.swing_modes is None
    assert ac.fan_mode == ac.swing_mode == "Auto"
    with pytest.raises(ServiceValidationError):
        ac.set_swing_mode("Up")
    assert sent == []


def test_missing_ac_states():
    ac, _ = _ac(None)
    ac._stateAttribUuids = {}
    assert ac.fan_modes is None
    assert ac.swing_modes is None


def test_ac_modes_keep_zero_id_and_reject_unknown_names():
    ac, sent = _ac('[{"id": 0, "name": "Low"}, {"id": 2, "name": "High"}]')
    assert ac.fan_modes == ac.swing_modes == ["Low", "High"]
    assert ac.fan_mode == ac.swing_mode == "Low"
    ac.set_fan_mode("Low")
    ac.set_swing_mode("High")
    with pytest.raises(ServiceValidationError):
        ac.set_fan_mode("Missing")
    assert sent == ["setFan/0", "setAirDir/2"]
