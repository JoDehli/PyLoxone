"""Sub-controls of existing blocks get a device of their own type below the
parent's device (structure file 17.3: LightControllerV2 "Subcontrols",
Intercom "Sub-Controls")."""

import json
from pathlib import Path

SNAPSHOT = Path(__file__).parent / "snapshots" / "controls_baseline_subcontrols.json"
LIGHT_CONTROLLER = "63746c3a-0183-9766-ffff-e67204c69676000131"


def _entries():
    return json.loads(SNAPSHOT.read_text())


def test_light_circuits_are_devices_of_their_own_type_below_the_controller():
    circuits = [e for e in _entries() if e["domain"] == "light" and e["device"].get("via_device")]
    assert circuits
    for entry in circuits:
        device = entry["device"]
        assert device["via_device"] == [[LIGHT_CONTROLLER, "loxone"]]
        assert device["model"] in {"Dimmer", "EIBDimmer", "Switch", "ColorPickerV2"}
        assert device["name"] == entry["original_name"]
        assert device["suggested_area"] == "Parlour"
    assert {e["device"]["model"] for e in circuits} == {"Dimmer", "Switch", "ColorPickerV2"}


def test_intercom_outputs_are_devices_below_the_intercom():
    outputs = [e for e in _entries() if e["device"].get("model") == "IntercomSubControl"]
    assert outputs
    for entry in outputs:
        assert entry["device"]["via_device"] == [["63746c3a-0165-9696-ffff-0496e7465726000101", "loxone"]]
