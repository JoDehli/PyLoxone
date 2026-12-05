"""Every platform that has registered controls must call build_control_entities.

Without the call the registered factories never run. Ventilation was once
registered without it, and only an unrelated count test noticed.
"""

from pathlib import Path

import pytest

from custom_components.loxone.controls import INDEX

PACKAGE = Path(__file__).resolve().parents[1] / "custom_components" / "loxone"
PLATFORMS = sorted({platform.value for platform, _ in INDEX})


@pytest.mark.parametrize("platform", PLATFORMS)
def test_platform_module_calls_build_control_entities(platform):
    text = (PACKAGE / f"{platform}.py").read_text(encoding="utf-8")
    assert "build_control_entities(" in text, f"{platform}.py does not call build_control_entities"
    assert f"Platform.{platform.upper()}" in text, f"{platform}.py does not pass Platform.{platform.upper()}"
