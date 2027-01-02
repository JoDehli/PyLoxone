"""Every control type in the registry is documented (AGENTS.md: docs stay in sync)."""

from pathlib import Path

import pytest

from custom_components.loxone.controls import INDEX

ROOT = Path(__file__).resolve().parents[1]
IMPLEMENTED = ROOT / "site-docs" / "developer" / "implemented-control-types.md"
SUPPORTED = ROOT / "site-docs" / "supported-devices.md"

REGISTERED_TYPES = sorted({control_type for _, control_type in INDEX})


def test_registry_has_types_to_check():
    assert REGISTERED_TYPES, "no registered control types; the docs check would be empty"


@pytest.mark.parametrize("doc", [IMPLEMENTED, SUPPORTED], ids=["developer", "user"])
def test_registered_types_are_documented(doc):
    text = doc.read_text(encoding="utf-8")
    missing = [control_type for control_type in REGISTERED_TYPES if f"`{control_type}`" not in text]
    assert not missing, f"missing in {doc.name}: {missing}"
