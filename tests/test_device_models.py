"""Every device's model is the structure file type of its control.

Checked over the entity snapshots (tests/snapshots), whose structures are the
fixtures. Only devices that are no control have another model.
"""

import json
from pathlib import Path

import pytest

TESTS = Path(__file__).parent
# Devices that are not controls: the structure file gives them no type.
NOT_CONTROLS = {"Miniserver (Gen 2)", "Window contact"}


def _types(value, found):
    if isinstance(value, dict):
        if "type" in value and "uuidAction" in value:
            found.add(value["type"])
        for item in value.values():
            _types(item, found)
    elif isinstance(value, list):
        for item in value:
            _types(item, found)
    return found


TYPES = set()
for _fixture in (TESTS / "fixtures").glob("LoxAPP3*.json"):
    _types(json.loads(_fixture.read_text()), TYPES)


@pytest.mark.parametrize("snapshot", sorted(p.name for p in (TESTS / "snapshots").glob("controls_*.json")))
def test_device_models_are_structure_types(snapshot):
    data = json.loads((TESTS / "snapshots" / snapshot).read_text())
    rows = data if isinstance(data, list) else data.get("entities", [])
    wrong = {
        (row.get("device") or {}).get("model"): row["entity_id"]
        for row in rows
        if (row.get("device") or {}).get("model") not in TYPES | NOT_CONTROLS | {None}
    }
    assert wrong == {}
